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


class CarbonActivityAutoencoder(ModuleBase):
    def __init__(self, num_activities: int = 6):
        if TORCH_AVAILABLE:
            super().__init__()
            in_dim = num_activities * 2
            self.encoder = nn.Sequential(
                nn.Linear(in_dim, 64), nn.BatchNorm1d(64), nn.ReLU(), nn.Linear(64, 32), nn.ReLU()
            )
            self.decoder = nn.Sequential(
                nn.Linear(32, 64), nn.ReLU(), nn.Linear(64, num_activities), nn.ReLU()
            )

    def forward(self, masked_input, mask):
        x = torch.cat([masked_input, mask], dim=-1)
        latent = self.encoder(x)
        out = self.decoder(latent)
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

        if self.use_torch and self.model is not None:
            self.model.train()
            optimizer = optim.AdamW(self.model.parameters(), lr=lr, weight_decay=1e-4)
            n_samples = len(X_scaled)
            X_tensor = torch.tensor(X_scaled, dtype=torch.float32)

            for _ in range(epochs):
                perm = torch.randperm(n_samples)
                for i in range(0, n_samples, batch_size):
                    batch_idx = perm[i : i + batch_size]
                    if len(batch_idx) < 2:
                        # BatchNorm1d requires >1 sample per batch during training.
                        continue
                    batch_target = X_tensor[batch_idx].to(self.device)

                    p_drop = rng.uniform(missing_prob_range[0], missing_prob_range[1])
                    mask_bool = torch.rand(batch_target.shape) > p_drop
                    mask = mask_bool.float().to(self.device)
                    masked_input = batch_target * mask

                    optimizer.zero_grad()
                    pred = self.model(masked_input, mask)
                    loss = self.loss_fn(pred, batch_target)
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

    def impute(self, X_incomplete: np.ndarray) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError(
                "CarbonImputer is not fitted: call fit() or load() a valid checkpoint "
                "before imputing. Refusing to reconstruct from an untrained network."
            )
        mask_bool = ~np.isnan(X_incomplete)

        if self.use_torch and self.model is not None:
            self.model.eval()
            mask_arr = mask_bool.astype(np.float32)
            scales = (
                self.col_scales
                if self.col_scales is not None
                else np.ones(X_incomplete.shape[1], dtype=np.float32)
            )
            filled_zero = np.where(mask_bool, X_incomplete / scales, 0.0).astype(np.float32)
            with torch.no_grad():
                t_input = torch.tensor(filled_zero, dtype=torch.float32).to(self.device)
                t_mask = torch.tensor(mask_arr, dtype=torch.float32).to(self.device)
                reconstructed = self.model(t_input, t_mask).cpu().numpy() * scales
            return np.where(mask_bool, X_incomplete, reconstructed)
        else:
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
            imputer.model.load_state_dict(ckpt["model_state_dict"])
            raw_means = ckpt.get("col_means", None)
            raw_scales = ckpt.get("col_scales", None)
            imputer.col_means = (
                np.asarray(raw_means, dtype=float) if raw_means is not None else None
            )
            imputer.col_scales = (
                np.asarray(raw_scales, dtype=float) if raw_scales is not None else None
            )
            imputer.model.eval()
            imputer.fitted = True
        except Exception:
            imputer.fitted = False
        return imputer
