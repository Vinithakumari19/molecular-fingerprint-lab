# Run-level measurements

The ± values are sample SD across three seeds. Δ is 2-propanol minus 1-propanol. Standard errors are in the JSON publication.

|Descriptor|1-propanol|2-propanol|Δ|
|---|---:|---:|---:|
|water_count|4.99867 ± 0.00902|4.95344 ± 0.04639|-0.04522|
|hydrogen_bonds|1.82022 ± 0.00800|1.88456 ± 0.00734|+0.06433|
|rdf_peak|1.85747 ± 0.07154|1.91328 ± 0.06770|+0.05581|
|rdf_peak_r_angstrom|2.75833 ± 0.02887|2.74167 ± 0.02887|-0.01667|
|hbond_residence_ps|3.18494 ± 0.05073|3.86300 ± 0.19348|+0.67807|
|dipole_cos_theta_shell1|-0.04930 ± 0.00047|-0.05017 ± 0.00191|-0.00087|
|tetrahedral_order_q_shell1|0.45305 ± 0.00164|0.45020 ± 0.00059|-0.00284|
|shell1_polar_waters|3.34089 ± 0.01077|3.26522 ± 0.01975|-0.07567|
|shell1_nonpolar_waters|1.65778 ± 0.01877|1.68822 ± 0.02677|+0.03044|
|shell2_waters|26.78978 ± 0.03398|26.59856 ± 0.05294|-0.19122|
|rdf_carbon_peak|1.22600 ± 0.01844|1.29005 ± 0.01226|+0.06405|
|hbonds_donor|0.76322 ± 0.00422|0.80711 ± 0.00938|+0.04389|
|hbonds_acceptor|1.05700 ± 0.00984|1.07744 ± 0.00763|+0.02044|
|water_count_std|1.49323 ± 0.01786|1.46624 ± 0.02489|-0.02698|
|hbonds_std|0.79390 ± 0.00570|0.79065 ± 0.00933|-0.00325|
|rdf_min1_r_angstrom|3.34167 ± 0.07638|3.34167 ± 0.02887|+0.00000|

## Thermodynamic diagnostics

Each half covers 1.5 ns. U is potential energy in kJ/mol. Different box sizes preclude comparing total energies as solute binding strengths.

|Solute|Seed|Mean K|Mean g/mL|U first half|U second half|
|---|---:|---:|---:|---:|---:|
|1-propanol|101|298.567|0.98501|-47359.13|-47347.37|
|1-propanol|202|298.338|0.98523|-47378.59|-47353.47|
|1-propanol|303|298.459|0.98528|-47355.16|-47356.05|
|2-propanol|101|298.576|0.98518|-48632.15|-48636.82|
|2-propanol|202|298.429|0.98511|-48615.30|-48648.20|
|2-propanol|303|298.661|0.98487|-48609.78|-48615.78|

## Grouped evaluation

|Model|Correct / 6|Macro F1|Confusion matrix|
|---|---:|---:|---|
|Logistic regression|6|1.000|[[3, 0], [0, 3]]|
|Random forest|6|1.000|[[3, 0], [0, 3]]|
|Linear SVM|6|1.000|[[3, 0], [0, 3]]|
