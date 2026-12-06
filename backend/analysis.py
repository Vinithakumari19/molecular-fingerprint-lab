
import pandas as pd


def load_hydration_data(file_path):
    """
    Load hydration features extracted from a molecular simulation.
    """
    try:
        data = pd.read_csv(file_path)

        required_columns = [
            "molecule",
            "water_count",
            "hydrogen_bonds",
            "rdf_peak"
        ]

        missing = [
            column for column in required_columns
            if column not in data.columns
        ]

        if missing:
            raise ValueError(
                f"Missing required columns: {missing}"
            )

        return data

    except FileNotFoundError:
        raise FileNotFoundError(
            f"Simulation data file not found: {file_path}"
        )


def compare_hydration_data(data):
    """
    Prepare a comparison of hydration features
    for 1-propanol and 2-propanol.
    """

    molecule_1 = data[
        data["molecule"].str.lower() == "1-propanol"
    ]

    molecule_2 = data[
        data["molecule"].str.lower() == "2-propanol"
    ]

    if molecule_1.empty or molecule_2.empty:
        raise ValueError(
            "Data for both molecules is required."
        )

    features = [
        "water_count",
        "hydrogen_bonds",
        "rdf_peak"
    ]

    comparison = {}

    for feature in features:
        comparison[feature] = {
            "1-propanol": float(molecule_1[feature].mean()),
            "2-propanol": float(molecule_2[feature].mean())
        }

    return comparison
