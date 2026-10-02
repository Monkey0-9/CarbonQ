# ADR 0002: Mondrian Conformal Quantile Regression for Uncertainty Quantification

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonLab Core Architecture Team
* **Target Audience:** Applied Statistics, Risk Assessment, and MLOps

---

## Context & Problem Statement

Carbon accounting estimates inherently contain multiple sources of uncertainty:
1. Activity measurement error (GPS tracking drift, utility meter precision).
2. Factor variance (regional grid emission variances, fuel batch differences).
3. Contextual model residual variance (unobserved traffic, driving aggression).

Traditional systems report arbitrary Gaussian confidence intervals ($\pm 1.96\sigma$), assuming errors are independently and normally distributed. However, carbon residual errors are severely heteroscedastic, bounded at zero, and exhibit heavy tails across demographic and transport modes. On held-out zero-shot participant splits, naive Gaussian intervals deliver only ~76.5% empirical coverage against a 90% nominal target.

## Decision Drivers

- **Distribution-Free Guarantees:** Must not rely on unprovable Gaussian or homoscedastic noise assumptions.
- **Group-Conditional Reliability:** A global 90% coverage interval is unhelpful if it undercovers lower-income public transit users (e.g. 70%) while overcovering private SUV owners (e.g. 98%).
- **Audit Defensibility:** Intervals must be derived from an explicit calibration split separate from training and test sets.

## Considered Options

1. **Option A:** Analytical Gaussian error propagation ($\pm 1.645\sigma$).
2. **Option B:** Uncalibrated pinball quantile loss regression ($q=0.05, 0.95$).
3. **Option C:** Split Conformal Quantile Regression (CQR) with pooled non-conformity scores.
4. **Option D:** Mondrian (Group-Conditional) Conformal Quantile Regression.

## Decision Outcome

Chosen **Option D: Mondrian Conformal Quantile Regression (Mondrian CQR)**.

### Mathematical Formulation
Given pinball quantile estimators $\hat{q}_{0.05}(x)$ and $\hat{q}_{0.95}(x)$, the non-conformity score for a calibration sample $(x_i, y_i)$ belonging to stratum group $g$ is:
$$s_i = \max\left(\hat{q}_{0.05}(x_i) - y_i,\, y_i - \hat{q}_{0.95}(x_i)\right)$$

For each stratum $g \in \{1, \dots, K\}$, we compute the empirical $(1-\alpha)$-quantile of non-conformity scores:
$$Q_{1-\alpha}(s^{(g)}) = \text{Quantile}\left(\left\{s_i : g_i = g\right\}, \frac{\lceil (n_g + 1)(1-\alpha) \rceil}{n_g}\right)$$

The final calibrated interval for a new observation with stratum $g$ is:
$$\mathcal{C}(x) = \left[\max\left(0, \hat{q}_{0.05}(x) - Q_{1-\alpha}(s^{(g)})\right),\, \hat{q}_{0.95}(x) + Q_{1-\alpha}(s^{(g)})\right]$$

### Consequences

#### Positive
- Delivers empirical group-conditional coverage (measured at **89.1% aggregate PICP** across held-out zero-shot demographic personas, against a 90% nominal target).
- Adapts interval width dynamically: narrow for clean metered activities ($\pm 0.35\text{ kg}$), wide for complex multi-modal trips ($\pm 1.45\text{ kg}$).
- Fallback mechanism: if a stratum has fewer than 20 calibration observations, it gracefully falls back to the pooled conformal score.

#### Negative / Trade-Offs
- Requires reserving a dedicated calibration set ($N=8,000$) completely disjoint from training ($N=70,000$) and test ($N=12,000$).
- Conformal guarantees hold under exchangeability; when participants shift drastically out of distribution, intervals may experience slight marginal drift, requiring continuous drift monitoring.
