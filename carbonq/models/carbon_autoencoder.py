"""
CarbonQ Carbon-Weighted Missing Activity Reconstruction Autoencoder
Implements specialized autoencoder with emission-factor-weighted loss L_carbon.
Target Standard: Section 2.4 & Experiment B Missingness Benchmarks.
"""

import os
from typing import Optional, Tuple

# Suppress heavy CUDA DLL allocations on memory-constrained Windows hosts
if "CUDA_VISIBLE_DEVICES" not in os.environ:
    os.environ["CUDA_VISIBLE_DEVICES"] = ""

import numpy as np

try:
    import torch
    import torch.nn as nn
    import torch.optim as optim

    TORCH_AVAILABLE = True
except (ImportError, OSError):
    TORCH_AVAILABLE = False
    torch = None
    nn = None
    optim = None

from sklearn.neural_network import MLPRegressor

ACTIVITY_COLS = ["km_car", "km_metro", "km_2w", "kwh_elec", "food_co2e", "waste_kg"]
EF_WEIGHTS = np.array([0.142, 0.038, 0.045, 0.716, 1.000, 0.550])


ModuleBase = nn.Module if (TORCH_AVAILABLE and nn is not None) else object


class CarbonWeightedLoss(ModuleBase):
    """
    L_carbon(phi) = sum_k EF_k * |A_k - A_hat_k|
                  + lambda_act * sum_k (A_k - A_hat_k)^2
    """

    def __init__(self, ef_weights=None, lambda_act: float = 0.05):
        self.lambda_act = lambda_act
        if TORCH_AVAILABLE:
            super().__init__()
            if ef_weights is not None:
                self.register_buffer("ef_weights", ef_weights)
            else:
                default_ef = torch.tensor(EF_WEIGHTS, dtype=torch.float32)
                self.register_buffer("ef_weights", default_ef)
        else:
            self.ef_weights = ef_weights if ef_weights is not None else EF_WEIGHTS

    def forward(self, pred, target):
        abs_err = torch.abs(pred - target)
        sq_err = torch.pow(pred - target, 2)
        weighted_l1 = torch.sum(self.ef_weights * abs_err, dim=-1)
        l2_component = self.lambda_act * torch.sum(sq_err, dim=-1)
        return torch.mean(weighted_l1 + l2_component)


class CarbonHeteroscedasticLoss(ModuleBase):
    """
    Emission-weighted Laplace NLL + L2 regularization for heteroscedastic imputation:
    L = sum_k EF_k * (|A_k - mu_k| / b_k + log(b_k)) + lambda_act * sum_k (A_k - mu_k)^2
    """

    def __init__(self, ef_weights=None, lambda_act: float = 0.05):
        self.lambda_act = lambda_act
        if TORCH_AVAILABLE:
            super().__init__()
            if ef_weights is not None:
                self.register_buffer("ef_weights", ef_weights)
            else:
                self.register_buffer("ef_weights", torch.tensor(EF_WEIGHTS, dtype=torch.float32))
        else:
            self.ef_weights = ef_weights if ef_weights is not None else EF_WEIGHTS

    def forward(self, pred_mean, log_scale, target):
        b = torch.exp(torch.clamp(log_scale, min=-4.0, max=3.0))
        abs_err = torch.abs(pred_mean - target)
        sq_err = torch.pow(pred_mean - target, 2)
        nll = torch.sum(self.ef_weights * (abs_err / b + torch.log(b)), dim=-1)
        l2_component = self.lambda_act * torch.sum(sq_err, dim=-1)
        return torch.mean(nll + l2_component)


class CarbonActivityAutoencoder(ModuleBase):
    def __init__(
        self, num_activities: int = 6, context_dim: int = 0, heteroscedastic: bool = False
    ):
        self.num_activities = num_activities
        self.context_dim = context_dim
        self.heteroscedastic = heteroscedastic
        if TORCH_AVAILABLE:
            super().__init__()
            in_dim = num_activities * 2 + context_dim
            self.encoder = nn.Sequential(
                nn.Linear(in_dim, 64), nn.BatchNorm1d(64), nn.ReLU(), nn.Linear(64, 32), nn.ReLU()
            )
            self.decoder = nn.Sequential(
                nn.Linear(32, 64), nn.ReLU(), nn.Linear(64, num_activities), nn.ReLU()
            )
            self.scale_head = (
                nn.Sequential(nn.Linear(32, 32), nn.ReLU(), nn.Linear(32, num_activities))
                if heteroscedastic
                else None
            )

    def forward(self, masked_input, mask, context=None):
        parts = [masked_input, mask]
        if self.context_dim > 0:
            if context is None:
                context = torch.zeros(
                    masked_input.shape[0],
                    self.context_dim,
                    dtype=masked_input.dtype,
                    device=masked_input.device,
                )
            parts.append(context)
        x = torch.cat(parts, dim=-1)
        latent = self.encoder(x)
        out = self.decoder(latent)
        if self.heteroscedastic and self.scale_head is not None:
            return out, self.scale_head(latent)
        return out


class CarbonImputer:
    """Wrapper for training, evaluating, and running the Autoencoder."""

    def __init__(self, device: str = "cpu", seed: int = 42):
        self.use_torch = TORCH_AVAILABLE
        self.device = None
        self.model = None
        self.loss_fn = None
        self.mlp_models = []
        self.col_means = None
        self.col_scales = None
        self.ctx_means = None
        self.ctx_scales = None
        self.context_dim = 0
        self.heteroscedastic = False
        self.seed = seed
        # An unfitted imputer must never be used: the autoencoder is randomly
        # initialised in __init__ and would emit physically meaningless values.
        self.fitted = False
        self._rng = np.random.RandomState(seed)

        if self.use_torch:
            try:
                torch.manual_seed(seed)
                np.random.seed(seed)
            except Exception:
                pass

        if self.use_torch:
            try:
                self.device = torch.device(
                    device if torch.cuda.is_available() and device.startswith("cuda") else "cpu"
                )
                self.model = CarbonActivityAutoencoder(num_activities=len(ACTIVITY_COLS)).to(
                    self.device
                )
                ef_tensor = torch.tensor(EF_WEIGHTS, dtype=torch.float32).to(self.device)
                self.loss_fn = CarbonWeightedLoss(ef_tensor)
            except Exception:
                self.use_torch = False

    def fit(
        self,
        X_clean: np.ndarray,
        epochs: int = 15,
        batch_size: int = 256,
        lr: float = 2e-3,
        missing_prob_range: Tuple[float, float] = (0.1, 0.5),
        seed: Optional[int] = None,
        context: Optional[np.ndarray] = None,
        heteroscedastic: bool = False,
    ) -> "CarbonImputer":
        if seed is None:
            seed = self.seed
        self.seed = seed
        if self.use_torch:
            torch.manual_seed(seed)
        rng = np.random.RandomState(seed)
        self._rng = rng

        self.col_means = np.nanmean(X_clean, axis=0)
        raw_std = np.nanstd(X_clean, axis=0)
        self.col_scales = np.where(raw_std > 1e-6, raw_std, 1.0)
        X_scaled = X_clean / self.col_scales

        ctx_scaled = None
        if context is not None:
            ctx_arr = np.asarray(context, dtype=np.float32)
            self.context_dim = int(ctx_arr.shape[1])
            self.ctx_means = np.nanmean(ctx_arr, axis=0)
            ctx_std = np.nanstd(ctx_arr, axis=0)
            self.ctx_scales = np.where(ctx_std > 1e-6, ctx_std, 1.0)
            ctx_scaled = (ctx_arr - self.ctx_means) / self.ctx_scales
        else:
            self.context_dim = 0

        self.heteroscedastic = bool(heteroscedastic)

        if self.use_torch:
            if self.context_dim > 0 or self.heteroscedastic:
                self.model = CarbonActivityAutoencoder(
                    num_activities=len(ACTIVITY_COLS),
                    context_dim=self.context_dim,
                    heteroscedastic=self.heteroscedastic,
                ).to(self.device)
                ef_tensor = torch.tensor(EF_WEIGHTS, dtype=torch.float32).to(self.device)
                self.loss_fn = (
                    CarbonHeteroscedasticLoss(ef_tensor)
                    if self.heteroscedastic
                    else CarbonWeightedLoss(ef_tensor)
                )

        if self.use_torch and self.model is not None:
            self.model.train()
            optimizer = optim.AdamW(self.model.parameters(), lr=lr, weight_decay=1e-4)
            n_samples = len(X_scaled)
            X_tensor = torch.tensor(X_scaled, dtype=torch.float32)
            ctx_tensor = (
                torch.tensor(ctx_scaled, dtype=torch.float32) if ctx_scaled is not None else None
            )

            for _ in range(epochs):
                perm = torch.randperm(n_samples)
                for i in range(0, n_samples, batch_size):
                    batch_idx = perm[i : i + batch_size]
                    if len(batch_idx) < 2:
                        # BatchNorm1d requires >1 sample per batch during training.
                        continue
                    batch_target = X_tensor[batch_idx].to(self.device)
                    batch_ctx = (
                        ctx_tensor[batch_idx].to(self.device) if ctx_tensor is not None else None
                    )

                    p_drop = rng.uniform(missing_prob_range[0], missing_prob_range[1])
                    mask_bool = torch.rand(batch_target.shape) > p_drop
                    mask = mask_bool.float().to(self.device)
                    masked_input = batch_target * mask

                    optimizer.zero_grad()
                    out = self.model(masked_input, mask, batch_ctx)
                    if self.heteroscedastic:
                        pred_mean, log_scale = out
                        loss = self.loss_fn(pred_mean, log_scale, batch_target)
                    else:
                        loss = self.loss_fn(out, batch_target)
                    loss.backward()
                    optimizer.step()
        else:
            self.mlp_models = []
            for j in range(len(ACTIVITY_COLS)):
                mlp = MLPRegressor(hidden_layer_sizes=(32, 16), max_iter=25, random_state=42)
                other_cols = [c for c in range(len(ACTIVITY_COLS)) if c != j]
                X_sub = X_clean[:3000, other_cols]
                y_sub = X_clean[:3000, j]
                mlp.fit(X_sub, y_sub)
                self.mlp_models.append(mlp)

        self.fitted = True
        return self

    def impute_with_uncertainty(
        self, X_incomplete: np.ndarray, context: Optional[np.ndarray] = None
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Returns (reconstructed_matrix, per_channel_scale_uncertainty)."""
        if not self.fitted:
            raise RuntimeError(
                "CarbonImputer is not fitted: call fit() or load() a valid checkpoint "
                "before imputing. Refusing to reconstruct from an untrained network."
            )
        mask_bool = ~np.isnan(X_incomplete)
        zeros_unc = np.zeros_like(X_incomplete, dtype=float)

        if self.use_torch and self.model is not None:
            self.model.eval()
            mask_arr = mask_bool.astype(np.float32)
            scales = (
                self.col_scales
                if self.col_scales is not None
                else np.ones(X_incomplete.shape[1], dtype=np.float32)
            )
            filled_zero = np.where(mask_bool, X_incomplete / scales, 0.0).astype(np.float32)
            t_ctx = None
            if self.context_dim > 0 and context is not None:
                ctx_arr = np.asarray(context, dtype=np.float32)
                if self.ctx_means is not None and self.ctx_scales is not None:
                    ctx_arr = (ctx_arr - self.ctx_means) / self.ctx_scales
                t_ctx = torch.tensor(ctx_arr, dtype=torch.float32).to(self.device)

            with torch.no_grad():
                t_input = torch.tensor(filled_zero, dtype=torch.float32).to(self.device)
                t_mask = torch.tensor(mask_arr, dtype=torch.float32).to(self.device)
                out = self.model(t_input, t_mask, t_ctx)
                if self.heteroscedastic and isinstance(out, tuple):
                    mean_t, log_scale_t = out
                    reconstructed = mean_t.cpu().numpy() * scales
                    unc = np.exp(np.clip(log_scale_t.cpu().numpy(), -4.0, 3.0)) * scales
                    unc = np.where(mask_bool, 0.0, unc)
                else:
                    reconstructed = out.cpu().numpy() * scales
                    unc = zeros_unc
            return np.where(mask_bool, X_incomplete, reconstructed), unc

        return self.impute(X_incomplete), zeros_unc

    def impute(
        self, X_incomplete: np.ndarray, context: Optional[np.ndarray] = None
    ) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError(
                "CarbonImputer is not fitted: call fit() or load() a valid checkpoint "
                "before imputing. Refusing to reconstruct from an untrained network."
            )
        if self.use_torch and self.model is not None:
            imputed, _ = self.impute_with_uncertainty(X_incomplete, context=context)
            return imputed
        mask_bool = ~np.isnan(X_incomplete)
        X_out = X_incomplete.copy()
        for j in range(len(ACTIVITY_COLS)):
            c_mean = self.col_means[j] if self.col_means is not None else 0.0
            X_out[~mask_bool[:, j], j] = c_mean

        if self.mlp_models:
            for j, mlp in enumerate(self.mlp_models):
                missing_rows = ~mask_bool[:, j]
                if np.any(missing_rows):
                    other_cols = [c for c in range(len(ACTIVITY_COLS)) if c != j]
                    preds = mlp.predict(X_out[missing_rows][:, other_cols])
                    X_out[missing_rows, j] = np.maximum(0.0, preds)
        return X_out

    def save(self, filepath: str) -> None:
        dirname = os.path.dirname(filepath)
        if dirname:
            os.makedirs(dirname, exist_ok=True)
        if self.use_torch and self.model is not None:
            torch.save(
                {
                    "model_state_dict": self.model.state_dict(),
                    "col_means": self.col_means.tolist() if self.col_means is not None else None,
                    "col_scales": self.col_scales.tolist() if self.col_scales is not None else None,
                    "ctx_means": self.ctx_means.tolist() if self.ctx_means is not None else None,
                    "ctx_scales": self.ctx_scales.tolist() if self.ctx_scales is not None else None,
                    "context_dim": self.context_dim,
                    "heteroscedastic": self.heteroscedastic,
                },
                filepath,
            )

    @classmethod
    def load(cls, filepath: str, device: str = "cpu") -> "CarbonImputer":
        """Loads a trained checkpoint.

        The returned imputer reports ``fitted is False`` when the checkpoint is
        absent or unreadable, and :meth:`impute` will then refuse to run. This
        prevents a silently random network from producing fake reconstructions.
        """
        imputer = cls(device=device)
        if not imputer.use_torch or not os.path.exists(filepath):
            return imputer
        try:
            try:
                ckpt = torch.load(filepath, map_location=imputer.device, weights_only=True)
            except Exception:
                ckpt = torch.load(filepath, map_location=imputer.device, weights_only=False)
            ctx_dim = int(ckpt.get("context_dim", 0))
            hetero = bool(ckpt.get("heteroscedastic", False))
            if ctx_dim > 0 or hetero:
                imputer.context_dim = ctx_dim
                imputer.heteroscedastic = hetero
                imputer.model = CarbonActivityAutoencoder(
                    num_activities=len(ACTIVITY_COLS),
                    context_dim=ctx_dim,
                    heteroscedastic=hetero,
                ).to(imputer.device)
            imputer.model.load_state_dict(ckpt["model_state_dict"])
            raw_means = ckpt.get("col_means", None)
            raw_scales = ckpt.get("col_scales", None)
            raw_cmeans = ckpt.get("ctx_means", None)
            raw_cscales = ckpt.get("ctx_scales", None)
            imputer.col_means = (
                np.asarray(raw_means, dtype=float) if raw_means is not None else None
            )
            imputer.col_scales = (
                np.asarray(raw_scales, dtype=float) if raw_scales is not None else None
            )
            imputer.ctx_means = (
                np.asarray(raw_cmeans, dtype=float) if raw_cmeans is not None else None
            )
            imputer.ctx_scales = (
                np.asarray(raw_cscales, dtype=float) if raw_cscales is not None else None
            )
            imputer.model.eval()
            imputer.fitted = True
        except Exception:
            imputer.fitted = False
        return imputer
