from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd
import rocks

from classy import config
from classy import index
from classy import utils
from classy.utils.logging import logger

DATA_KWARGS = {}

# Release-specific parameters. The directory name is the first part of the
# filename in the index and is used to identify the release of a spectrum.
# The key is the archive column that the filename of a spectrum is built from.
RELEASES = {
    "DR3": {
        "dir": "gaia",
        "source": "GaiaDR3",
        "url": "http://cdn.gea.esac.esa.int/Gaia/gdr3/Solar_system/sso_reflectance_spectrum/",
        "suffix": ".csv.gz",
        "key": "denomination",
        "shortbib": "Galluccio+ 2022",
        "bibcode": "2022arXiv220612174G",
        # Fixed wavelength range and sampling of all DR3 spectra
        "wave": (0.374, 1.034, 16),
    },
    "DR4": {
        "dir": "gaia_dr4",
        "source": "GaiaDR4",
        "url": "https://cdn.gea.esac.esa.int/Gaia/gdr4/Solar_system/",
        "suffix": ".parquet",
        "key": "source_id",
        "shortbib": "Gaia Collaboration",  # TODO: update once the DR4 paper is out
        "bibcode": "",
        # Wavelength range and sampling are derived from the data
        "wave": None,
    },
}

# Map archive column names to classy naming scheme
COLUMNS = {
    "wavelength": "wave",
    "reflectance_spectrum": "refl",
    "reflectance_spectrum_err": "refl_err",  # DR3
    "reflectance_spectrum_error": "refl_err",  # DR4
    "reflectance_spectrum_flag": "flag",
}

# Archive columns recorded as spectrum attributes
META = [
    "source_id",
    "number_mp",
    "solution_id",
    "denomination",
    "nb_samples",
    "num_of_spectra",
]


def _get_release(filename):
    """Identify the Gaia release from the filename of a spectrum in the index."""
    dir_ = Path(filename).parts[0]

    for release, props in RELEASES.items():
        if props["dir"] == dir_:
            return release
    raise ValueError(f"Unknown Gaia release directory '{dir_}'.")


def _read_part(path):
    """Read a part of the Gaia archive and adapt it to the classy naming scheme."""
    if path.suffix == ".parquet":
        part = pd.read_parquet(path)
    else:
        part = pd.read_csv(path, compression="gzip", comment="#")

    part = part.rename(columns=COLUMNS)
    part["wave"] /= 1000  # to micron
    return part


def _build_index():
    for release in RELEASES:
        PATH = config.PATH_DATA / RELEASES[release]["dir"]

        if not PATH.is_dir():
            continue

        _build_index_release(release)


def _build_index_release(release):
    props = RELEASES[release]
    PATH = config.PATH_DATA / props["dir"]

    entries = []

    for path_archive in sorted(PATH.glob(f"*{props['suffix']}")):
        idx = path_archive.name.split(".")[0]
        part = _read_part(path_archive)

        PATH_PART = PATH / f"part{idx}"
        PATH_PART.mkdir(exist_ok=True)

        # Get wavelength range and sampling of each spectrum
        if props["wave"] is None:
            wave = (
                part[~pd.isna(part.refl)]
                .groupby(props["key"])
                .wave.agg(wave_min="min", wave_max="max", N="count")
                .reset_index()
            )

        # One row per spectrum
        part = part.drop_duplicates(subset=props["key"])

        # Unnumbered objects with a name rather than a designation are planetary
        # satellites, e.g. Rhea. rocks would resolve them to the asteroid of that name
        is_satellite = pd.isna(part.number_mp) & ~part.denomination.str.contains(
            r"\d", na=False
        )
        part = part[~is_satellite]

        # Create list of identifiers from number and name columns
        ids = [
            int(number) if not pd.isna(number) else denomination
            for number, denomination in zip(part.number_mp, part.denomination)
        ]
        names, numbers = zip(*rocks.id(ids))

        part["name"] = names
        part["number"] = numbers

        # Skip objects unknown to SsoDNet
        part = part[~pd.isna(part.name)]

        part = part.drop_duplicates(subset="name")
        part["filename"] = part[props["key"]].apply(
            lambda d: f"{props['dir']}/part{idx}/{d}.csv"
        )

        # Add metadata
        if props["wave"] is None:
            part = part.merge(wave, on=props["key"], how="left")
            part = part[part.N > 0]
        else:
            part["wave_min"], part["wave_max"], part["N"] = props["wave"]

        part["shortbib"] = props["shortbib"]
        part["bibcode"] = props["bibcode"]
        part["date_obs"] = ""
        part["source"] = props["source"]
        part["host"] = "Gaia"
        part["module"] = "gaia"

        entries.append(part)

    if not entries:
        return

    entries = pd.concat(entries)
    index.add(entries)


def _load_virtual_file(idx):
    """Make Gaia archive compatible with one-file-one-spectrum approach
    without creating 65k actual files.
    """
    props = RELEASES[_get_release(idx.name)]
    PATH = config.PATH_DATA / props["dir"]

    # Load part and select asteroid by the key encoded in the filename
    part = str(Path(idx.name).parent.name).strip("part")
    part = _read_part(PATH / f"{part}{props['suffix']}")
    part = part[part[props["key"]].astype(str) == Path(idx.name).stem]

    part = part[~pd.isna(part.refl)]
    return part


def _transform_data(idx, data):
    """Apply module-specific data transforms."""

    # Apply correction by Tinaut-Ruano+ 2023 to DR3 only
    if _get_release(idx.name) == "DR3":
        CORR = [1.07, 1.05, 1.02, 1.01, 1.00]
        refl = data["refl"].to_numpy(copy=True)
        refl[: len(CORR)] *= CORR
        data.refl = refl

    # Record metadata
    meta = {col: data[col].values[0] for col in META if col in data.columns}

    # Slim down data
    data = data[["wave", "refl", "refl_err", "flag"]]
    return data, meta


def _retrieve_spectra():
    """Retrieve Gaia DR3 and DR4 reflectance spectra to cache."""
    _retrieve_spectra_dr3()
    _retrieve_spectra_dr4()


def _get_files(url, suffix):
    """Get list of archive files from checksum file."""
    try:
        with urlopen(f"{url}_MD5SUM.txt", timeout=30) as response:
            md5sums = response.read().decode()
    except Exception:
        md5sums = ""

    files = [
        line.split()[-1].lstrip("./")
        for line in md5sums.splitlines()
        if line.strip().endswith(suffix)
    ]

    # Missing files are redirected to the CDN file browser
    if not files:
        logger.warning(f"Gaia spectra are not available at {url}")
    return files


def _retrieve_spectra_dr3():
    props = RELEASES["DR3"]

    files = _get_files(props["url"], ".csv.gz")

    if not files:
        return

    # Create directory structure
    PATH_GAIA = config.PATH_DATA / props["dir"]
    PATH_GAIA.mkdir(parents=True, exist_ok=True)

    # ------
    # Retrieve observations
    for file in files:
        # SsoReflectanceSpectrum_00.csv.gz -> 00.csv.gz
        PATH_ARCHIVE = PATH_GAIA / file.split("_")[-1]

        if not PATH_ARCHIVE.is_file():
            utils.download.archive(
                f"{props['url']}{file}", PATH_ARCHIVE, progress=False, remove=False
            )


def _retrieve_spectra_dr4():
    """Retrieve DR4 reflectance spectra and add the asteroid identifiers
    from the sso_source table, which DR4 no longer includes in the spectra."""
    props = RELEASES["DR4"]
    URL_SPECTRA = f"{props['url']}SsoReflectanceSpectrum/"
    URL_SOURCE = f"{props['url']}SsoSource/"

    files = _get_files(URL_SPECTRA, ".parquet")

    if not files:
        return

    # Create directory structure
    PATH_GAIA = config.PATH_DATA / props["dir"]
    PATH_GAIA.mkdir(parents=True, exist_ok=True)

    # ------
    # Retrieve observations
    for file in files:
        # data/bin=00/SsoReflectanceSpectrum_00_001.parquet -> 00.parquet
        bin_ = file.split("_")[-2]
        PATH_ARCHIVE = PATH_GAIA / f"{bin_}.parquet"

        if PATH_ARCHIVE.is_file():
            continue

        PATH_SPECTRA = PATH_GAIA / f"spectra_{bin_}.parquet"
        PATH_SOURCE = PATH_GAIA / f"source_{bin_}.parquet"

        file_source = file.replace("SsoReflectanceSpectrum", "SsoSource")

        for url, path in [
            (f"{URL_SPECTRA}{file}", PATH_SPECTRA),
            (f"{URL_SOURCE}{file_source}", PATH_SOURCE),
        ]:
            if not utils.download.archive(url, path, progress=False, remove=False):
                return

        # Only keep objects with spectra
        spectra = pd.read_parquet(PATH_SPECTRA)
        spectra = spectra[spectra.wavelength.notna()]

        source = pd.read_parquet(
            PATH_SOURCE, columns=["source_id", "number_mp", "denomination"]
        )
        source["number_mp"] = source.number_mp.replace(0, np.nan)

        # Some objects are listed twice in sso_source, e.g. (433) Eros
        source = source.drop_duplicates(subset="source_id")
        spectra = spectra.merge(source, on="source_id", how="left")

        # One row per wavelength as in DR3
        spectra = spectra.explode(
            [
                "wavelength",
                "reflectance_spectrum",
                "reflectance_spectrum_error",
                "reflectance_spectrum_flag",
            ]
        )
        spectra = spectra.astype(
            {
                "wavelength": float,
                "reflectance_spectrum": float,
                "reflectance_spectrum_error": float,
                "reflectance_spectrum_flag": int,
            }
        )
        spectra.to_parquet(PATH_ARCHIVE, index=False)

        PATH_SPECTRA.unlink()
        PATH_SOURCE.unlink()


# def _create_spectra_files(part, PATH_PART):
#     for denomination, obs in part.groupby("denomination"):
#         PATH_FILE = PATH_PART / f"{denomination}.csv"
#         if not PATH_FILE.is_file():
#             obs.to_csv(PATH_FILE, index=False)
