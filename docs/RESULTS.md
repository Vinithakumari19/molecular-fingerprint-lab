# Can surrounding water distinguish propanol isomers?

**These simulations show distinct hydrogen-bond patterns for the two isomers.** The difference is clearest in the number and persistence of solute–water hydrogen bonds. Six trajectories provide a pilot comparison, with substantial uncertainty about repeatability in other systems.

## What the trajectories show

The six 3 ns trajectories contribute 18 ns of sampled production and 18,000 saved frames. Each row in the analysis is one independent run. Values below are the mean ± sample SD across three seeds per molecule.

|Observable|1-propanol|2-propanol|
|---|---:|---:|
|First-shell waters|4.999 ± 0.009|4.953 ± 0.046|
|Solute–water hydrogen bonds|1.820 ± 0.008|1.885 ± 0.007|
|Intermittent H-bond integral, ps|3.185 ± 0.051|3.863 ± 0.193|
|O–O RDF peak height|1.857 ± 0.072|1.913 ± 0.068|
|O–O RDF peak radius, Å|2.758 ± 0.029|2.742 ± 0.029|
|First-shell dipole cosine|−0.0493 ± 0.0005|−0.0502 ± 0.0019|
|First-shell tetrahedral q|0.4531 ± 0.0016|0.4502 ± 0.0006|

![Replicate RDF curves and counts](hydration.png)

The solid curves are three-run means and the bands are one sample SD. Each point in the lower panels represents a single run. Dashed lines show means.

All three 2-propanol runs had more hydrogen bonds and longer intermittent correlations than the three 1-propanol runs. The difference was about 0.064 bonds and 0.678 ps. Both donor and acceptor counts contributed. The 2-propanol residence estimates ranged from 3.66 to 4.04 ps, compared with 3.15 to 3.24 ps for 1-propanol. The integrated correlation allows bonds to reform and depends on the chosen 50 ps window.

The average first-shell counts differ by only about 0.045 waters, and run values overlap. The mean peak positions differ by less than one 0.05 Å RDF bin. Neither observation alone provides a stable diagnostic. The dipole averages are close to zero and may hide a broad distribution of local orientations.

## Possible explanation and competing explanations

Moving the hydroxyl from an end carbon to the middle changes the space available to neighboring waters. Slightly fewer waters around the polar site together with more hydrogen bonds could arise if a larger fraction of neighboring waters adopts the required angle. The trajectories summarized here do not isolate that mechanism. Distinct AM1-BCC charge distributions, system sizes and finite sampling can also affect these estimates. A matched-volume study with angle distributions, longer runs and additional conformations would help separate those effects.

## Exploratory classification

![Descriptive PCA, random forest importance and grouped confusion matrices](learning.png)

Logistic regression, random forest and linear SVM each classified 6 of 6 held-out runs correctly (macro F1 1.00). All three matrices have three correct predictions per class and no errors. These are the same six test observations across models, not 18 independent successes. The largest mean forest importance values were the residence integral (19.4%) and hydrogen-bond count (18.7%). Each fit used only four examples, so those rankings are particularly fragile. The first two principal components explain 50.9% and 23.8% of standardized variance. No actual classifier was fit to those plotted components.

See the [numerical results](MEASUREMENTS.md) for all features, half-run diagnostics and the three confusion matrices. The PCA uses all six points for visualization only. Each classification fold uses a separate scaler fit on four runs and holds out the other two by seed. A single changed prediction shifts accuracy by 16.7 percentage points. No claim about unseen molecules or experimental identification follows from this benchmark.

The [methods](METHODS.md) describe the exact selection rules, parameterization, sampling interval and limitations. The [CSV](../data/hydration_features.csv) includes one SHA-256 digest per run. The [publication](../data/benchmark.json) includes the corresponding run metadata, complete RDF traces and held-out predictions.
