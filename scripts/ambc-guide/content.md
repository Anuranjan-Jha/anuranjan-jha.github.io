# AmBC Detection Fundamentals: Independent RF Source Samples

## system-model | System Model
Consider a single-antenna ambient RF source, a passive backscatter tag, and a single-antenna reader. The tag transmits a binary symbol \(d\in\{0,1\}\) by modulating the incident RF signal. One tag symbol and all channel gains are held constant over \(N\) observations, where \(N\) is a positive integer. The complex baseband signal at the reader is expressed as
$$
y[n]=\big(h_{\mathrm{sr}}+\zeta d h_{\mathrm{st}}h_{\mathrm{tr}}\big)s[n]+w[n],\quad n=1,\ldots,N.
\label{eq:received-signal}
$$
- \(y[n]\): Complex baseband sample received at the reader.
- \(s[n]\): Ambient RF source sample with average power \(P_s=\mathbb{E}[|s[n]|^2]\).
- \(h_{\mathrm{sr}},h_{\mathrm{st}},h_{\mathrm{tr}}\): Scalar complex channel gains of the source–reader, source–tag and tag–reader links, respectively.
- \(d\): Tag symbol; \(d=0\) denotes ideal nonreflection and \(d=1\) denotes reflection.
- \(\zeta\): Dimensionless complex reflection coefficient.
- \(w[n]\): Zero-mean proper complex Gaussian noise sample, independent of the source, with variance \(\sigma^2>0\).
- \(\mathbf y=[y[1],\ldots,y[N]]^{\mathrm{T}}\): Received-signal column vector obtained using the ordinary transpose (without conjugation) to stack all \(N\) samples. With \(\mathbf s=[s[1],\ldots,s[N]]^{\mathrm{T}}\) and \(\mathbf w=[w[1],\ldots,w[N]]^{\mathrm{T}}\), all three vectors belong to \(\mathbb C^{N\times1}\), and \(\mathbf y=(h_{\mathrm{sr}}+\zeta d h_{\mathrm{st}}h_{\mathrm{tr}})\mathbf s+\mathbf w\).
### Interpretation
The reflected component is a scaled version of the incident RF signal, not an independent waveform. Consequently, the direct and backscattered components combine coherently at the reader.

## hypotheses | Binary Hypotheses and Conditional Distributions
For the baseline model, the source samples are independent and identically distributed (i.i.d.) zero-mean proper complex Gaussian variables, as are the noise samples. Under each hypothesis, the source and noise vectors are mutually independent, with the same respective distributions for both hypotheses. Condition on known, deterministic block channel gains. Define \(h_0=h_{\mathrm{sr}}\) and \(h_1=h_{\mathrm{sr}}+\zeta h_{\mathrm{st}}h_{\mathrm{tr}}\). Setting \(d=i\) in \eqref{eq:received-signal}, the binary hypothesis test and associated conditional distributions are
$$
\begin{aligned}
\mathcal H_i:\quad y[n]&=h_i s[n]+w[n],\quad i\in\{0,1\},\\
s[n]&\sim\mathcal{CN}(0,P_s),\\
w[n]&\sim\mathcal{CN}(0,\sigma^2),\\
y[n]\mid\mathcal H_i&\sim\mathcal{CN}(0,v_i),\\
v_i&=|h_i|^2P_s+\sigma^2,\\
\mathbf y\mid\mathcal H_i&\sim\mathcal{CN}(\mathbf 0,v_i\mathbf I_N).
\end{aligned}
\label{eq:conditional-model}
$$
- \(\mathcal H_0\): Null hypothesis, corresponding to \(d=0\).
- \(\mathcal H_1\): Alternative hypothesis, corresponding to \(d=1\).
- \(h_i\): Effective scalar channel under \(\mathcal H_i\).
- \(v_i\): Strictly positive conditional variance (equal to the received power \(\mathbb E[|y[n]|^2\mid\mathcal H_i]\) since the conditional mean is zero). The real and imaginary components are independent, each with variance \(v_i/2\).
- \(\mathbf s\sim\mathcal{CN}(\mathbf 0,P_s\mathbf I_N)\) and \(\mathbf w\sim\mathcal{CN}(\mathbf 0,\sigma^2\mathbf I_N)\): Independent source and noise column vectors, with covariance matrices \(\mathbf C_s=P_s\mathbf I_N\) and \(\mathbf C_w=\sigma^2\mathbf I_N\), respectively.
- \(\mathbf C_{y\mid i}=\mathbb E[\mathbf y\mathbf y^{\mathrm{H}}\mid\mathcal H_i]=v_i\mathbf I_N\): Conditional received covariance. All three covariance matrices are \(N\times N\); the zero mean is an \(N\times1\) column vector.
### Proof
The conditional mean is zero. Since the source and noise are independent and zero mean, the mixed expectation involving the conjugated noise sample vanishes. Thus,
$$
\begin{aligned}
\mathbb E[|y[n]|^2\mid\mathcal H_i]&=|h_i|^2P_s+\sigma^2+2\Re\{h_i\mathbb E[s[n]w[n]^*]\}\\
&=|h_i|^2P_s+\sigma^2.
\end{aligned}
\label{eq:conditional-variance}
$$
The variance in \eqref{eq:conditional-variance}, together with joint proper Gaussianity and independence across samples, gives the positive definite diagonal covariance and vector distribution in \eqref{eq:conditional-model}.

## test-statistic | Neyman–Pearson Detector
Using the stacked observation vector \(\mathbf y\) and the conditional model in \eqref{eq:conditional-model}, the Neyman–Pearson (NP) detector maximizes the conditional detection probability subject to a prescribed false-alarm probability for these two simple hypotheses. The log-likelihood ratio (LLR) is monotonic in the energy statistic for unequal conditional variances:
$$
\begin{aligned}
T(\mathbf y)&=\sum_{n=1}^{N}|y[n]|^2=\mathbf y^{\mathrm{H}}\mathbf y,\\
\ell(\mathbf y)&=\ln\frac{p(\mathbf y\mid\mathcal H_1)}{p(\mathbf y\mid\mathcal H_0)}\\
&=N\ln\frac{v_0}{v_1}+\left(\frac1{v_0}-\frac1{v_1}\right)T(\mathbf y).
\end{aligned}
\label{eq:llr}
$$
- \(T(\mathbf y)\): Sum of the squared magnitudes of the \(N\) observations; it is not the sample-average energy.
- \(\ell(\mathbf y)\): Dimensionless LLR obtained from the joint conditional densities.
- \(\gamma\): Dimensionless decision threshold for the LLR. For \(v_1>v_0\), the equivalent decision rule is \(T(\mathbf y)>\eta\), with the energy threshold \(\eta\) calibrated under \(\mathcal H_0\).
### Proof
The joint conditional probability density function (PDF) under \(\mathcal H_i\) is the product of the \(N\) proper complex Gaussian densities:
$$
p(\mathbf y\mid\mathcal H_i)=(\pi v_i)^{-N}\exp\left(-\frac{T(\mathbf y)}{v_i}\right).
\label{eq:joint-density}
$$
Substituting the joint density in \eqref{eq:joint-density} into the LLR and collecting like terms yields \eqref{eq:llr}. For \(v_1>v_0\), the coefficient of \(T(\mathbf y)\) is positive. An upper-tail energy test is therefore equivalent to the NP likelihood-ratio test. For \(v_1<v_0\), the decision inequality reverses. In the equality case, the two conditional distributions coincide.
### Interpretation
The backscattered contribution can combine destructively with the direct path. The condition \(v_1>v_0\) must not be assumed universally. Sections IV and V consider this upper-tail case before addressing the complementary case.

## false-alarm | Probability of False Alarm
For an upper-tail decision rule with \(\eta\geq0\), the false-alarm probability is the probability of declaring \(\mathcal H_1\) under \(\mathcal H_0\). Since the normalized total energy has a unit-scale Gamma distribution, the exact finite-sample expression is
$$
\begin{aligned}
\frac{T(\mathbf y)}{v_i}\mid\mathcal H_i&\sim\operatorname{Gamma}(N,1),\\
P_{\mathrm{FA}}&=\Pr(T(\mathbf y)>\eta\mid\mathcal H_0)\\
&=Q_{\Gamma}\left(N,\frac{\eta}{v_0}\right)\\
&=\exp(-\eta/v_0)\sum_{k=0}^{N-1}\frac{(\eta/v_0)^k}{k!}.
\end{aligned}
\label{eq:false-alarm}
$$
- \(\operatorname{Gamma}(N,1)\): Gamma distribution with shape \(N\) and scale one.
- \(Q_{\Gamma}(a,x)=\Gamma(a,x)/\Gamma(a)\): Regularized upper incomplete Gamma function (survival function of the unit-scale Gamma distribution with positive shape parameter \(a\) and nonnegative argument \(x\)), distinct from the Gaussian Q-function.
- \(P_{\mathrm{FA}}\): Conditional false-alarm probability in \([0,1]\).
- \(\eta/v_0\): Dimensionless normalized energy threshold.
### Proof
The independent real and imaginary components of \(y[n]\mid\mathcal H_i\) have variance \(v_i/2\). Hence, \(|y[n]|^2/v_i\) is a unit-mean exponential random variable. Summing \(N\) independent such variables gives the Gamma distribution. Equivalently,
$$
\frac{2T(\mathbf y)}{v_i}\mid\mathcal H_i\sim\chi^2_{2N}.
\label{eq:chi-square}
$$
The chi-squared distribution in \eqref{eq:chi-square} has \(2N\) degrees of freedom. Dividing the chi-squared variable by two recovers the unit-scale Gamma law. For integer \(N\), integration by parts yields the finite sum in \eqref{eq:false-alarm}. No Gaussian approximation is invoked.
### Threshold Calibration
For a prescribed \(P_{\mathrm{FA}}=\alpha\in(0,1)\), inversion of \eqref{eq:false-alarm} with respect to the second argument of the strictly decreasing Gamma survival function yields
$$
\eta=v_0Q_{\Gamma}^{-1}(N,\alpha).
\label{eq:threshold}
$$

## detection-probability | Probability of Detection
The detection probability is evaluated under \(\mathcal H_1\) using the same threshold calibrated under \(\mathcal H_0\). Thus, for \(v_1>v_0\), the exact conditional operating characteristic is
$$
\begin{aligned}
P_{\mathrm D}&=\Pr(T(\mathbf y)>\eta\mid\mathcal H_1)\\
&=Q_{\Gamma}\left(N,\frac{\eta}{v_1}\right)\\
&=\exp(-\eta/v_1)\sum_{k=0}^{N-1}\frac{(\eta/v_1)^k}{k!},\\
P_{\mathrm D}&=Q_{\Gamma}\left(N,\frac{v_0}{v_1}Q_{\Gamma}^{-1}(N,\alpha)\right).
\end{aligned}
\label{eq:detection}
$$
- \(P_{\mathrm D}\): Conditional probability of a correct declaration of \(\mathcal H_1\).
- \(v_1\): Conditional variance under the reflecting hypothesis.
- \(\alpha\): Prescribed false-alarm probability; the threshold is unchanged between the hypotheses.
- \(v_0/v_1\): Ratio of conditional variances. For finite positive \(N\), \(0<\alpha<1\), and \(v_1>v_0\), one obtains \(P_{\mathrm D}>\alpha\).
### Proof
Under \(\mathcal H_1\), \(T(\mathbf y)/v_1\) follows the same unit-scale Gamma family. Substituting the calibrated threshold in \eqref{eq:threshold} yields the last equality in \eqref{eq:detection}. If \(v_1<v_0\), the lower-tail NP test instead uses \(T(\mathbf y)<\eta\). Defining the unit-scale Gamma cumulative distribution function (CDF) as \(F_{\Gamma}=1-Q_{\Gamma}\), its operating point is
$$
\eta=v_0F_{\Gamma}^{-1}(N,\alpha),\qquad P_{\mathrm D}=F_{\Gamma}(N,\eta/v_1).
\label{eq:lower-tail}
$$
Equation \eqref{eq:lower-tail} applies only when \(v_1<v_0\). If \(v_1=v_0\), every test has \(P_{\mathrm D}=P_{\mathrm{FA}}\) because the conditional densities coincide. In a fading model, conditional probabilities must be averaged with respect to the specified channel distribution; the expressions above are not fading-averaged results.
### Numerical Consistency Check
For \(N=1\), \(\alpha=0.1\), and \(v_1/v_0=2\), the normalized threshold is \(\eta/v_0=-\ln(0.1)\approx2.3026\). The resulting \(P_{\mathrm D}=\alpha^{v_0/v_1}\approx0.3162\), which exceeds the prescribed false-alarm probability.

## correlated-source | Extension to Correlated Ambient RF Source Signals
For temporally correlated source samples, retain the independent source and noise vectors and the block-constant channel model, but let \(\mathbf s\sim\mathcal{CN}(\mathbf 0,\mathbf C_s)\) and \(\mathbf w\sim\mathcal{CN}(\mathbf 0,\sigma^2\mathbf I_N)\). Thus, \(\mathbf y\mid\mathcal H_i\sim\mathcal{CN}(\mathbf 0,\mathbf C_{y\mid i})\). The conditional received covariance and the NP LLR are
$$
\begin{aligned}
\mathbf C_{y\mid i}&=|h_i|^2\mathbf C_s+\sigma^2\mathbf I_N,\\
T_{\mathrm o}(\mathbf y)&=\mathbf y^{\mathrm{H}}\big(\mathbf C_{y\mid 0}^{-1}-\mathbf C_{y\mid 1}^{-1}\big)\mathbf y,\\
\ell(\mathbf y)&=\ln\frac{\det(\mathbf C_{y\mid 0})}{\det(\mathbf C_{y\mid 1})}+T_{\mathrm o}(\mathbf y).
\end{aligned}
\label{eq:correlated-llr}
$$
- \(\mathbf C_s\in\mathbb C^{N\times N}\): Hermitian positive semidefinite source covariance matrix, with diagonal entries denoting sample variances and off-diagonal entries denoting cross-covariances between distinct samples. When all samples have power \(P_s\), the diagonal entries are all \(P_s\).
- \(\mathbf C_{y\mid i}\): Hermitian positive definite conditional received covariance of dimension \(N\times N\), since \(\mathbf C_s\) is positive semidefinite and \(\sigma^2>0\). Its inverse exists, and its determinant is strictly positive.
- \(T_{\mathrm o}(\mathbf y)\): Dimensionless covariance-weighted quadratic form; it may be signed depending on the channel gains.
- \(\mathbf y^{\mathrm{H}}\): Hermitian transpose; the quadratic form is real because its weighting matrix is Hermitian.
### Proof
The proper complex Gaussian PDF under \(\mathcal H_i\) has normalization \(1/(\pi^N\det(\mathbf C_{y\mid i}))\) and exponent \(-\mathbf y^{\mathrm{H}}\mathbf C_{y\mid i}^{-1}\mathbf y\). The LLR in \eqref{eq:correlated-llr} follows directly from the ratio of the two conditional densities. Since the two received covariance matrices are affine functions of the common source covariance, they share an orthonormal eigenbasis. Let \(\lambda_k\geq0\) denote the eigenvalues of \(\mathbf C_s\), and let \(\mathbf U\in\mathbb C^{N\times N}\) be the unitary matrix of corresponding orthonormal eigenvectors, so that \(\mathbf U^{\mathrm{H}}\mathbf U=\mathbf I_N\). Then,
$$
\begin{aligned}
\mathbf C_s&=\mathbf U\operatorname{diag}(\lambda_1,\ldots,\lambda_N)\mathbf U^{\mathrm{H}},\\
v_{i,k}&=|h_i|^2\lambda_k+\sigma^2,\qquad \widetilde{\mathbf y}=\mathbf U^{\mathrm{H}}\mathbf y,\\
T_{\mathrm o}(\mathbf y)&=\sum_{k=1}^{N}\left(\frac1{v_{0,k}}-\frac1{v_{1,k}}\right)|\widetilde y_k|^2.
\end{aligned}
\label{eq:eigenmode}
$$
In the eigenbasis of \eqref{eq:eigenmode}, \(\widetilde{\mathbf y}\in\mathbb C^{N\times1}\) has diagonal conditional covariance \(\operatorname{diag}(v_{i,1},\ldots,v_{i,N})\). Its \(k\)th scalar component under \(\mathcal H_i\) is zero-mean proper complex Gaussian with strictly positive variance \(v_{i,k}\); the components are mutually independent. Therefore, the conditional distribution of the statistic is that of a weighted sum of independent unit-mean exponential variables, with weights \(v_{i,k}(1/v_{0,k}-1/v_{1,k})\). In general, these weights are unequal, and the simple Gamma-tail expressions in Sections IV and V do not apply. A decision threshold requires the appropriate conditional distribution of this quadratic form.
### Consistency with the Baseline
For \(\mathbf C_s=P_s\mathbf I_N\), the conditional covariance reduces to \(v_i\mathbf I_N\), recovering the energy-based LLR in Section III. The correlated-source formulation connects to the published EuCNC/6G Summit 2025 work; this guide is a foundational conditional derivation, not a reproduction of all results of that paper.
