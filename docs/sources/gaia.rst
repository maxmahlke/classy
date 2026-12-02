Gaia DR3 and DR4
----------------

``classy`` provides the reflectance spectra of both Gaia DR3 and DR4. Select
them with ``source='GaiaDR3'`` or ``source='GaiaDR4'``. ``source='Gaia'``
refers to the latest release, DR4.

.. code-block:: python

   >>> import classy
   >>> classy.Spectra(1, source='Gaia')  # same as source='GaiaDR4'
   >>> classy.Spectra(1, source='GaiaDR3')

.. image:: gfx/sources/gaia_foshan.png
   :class: only-light
   :align: center
   :width: 600

.. image:: gfx/sources/gaia_foshan_dark.png
   :class: only-dark
   :align: center
   :width: 600

.. tab-set::

  .. tab-item:: Overview

    +---------+-------------------+-----------------------+------------------------+-------------------------------------------------------------------------------------+
    | Release | Number of Spectra | :math:`\lambda_{min}` | :math:`\lambda_{max}`  | Reference                                                                           |
    +---------+-------------------+-----------------------+------------------------+-------------------------------------------------------------------------------------+
    | DR3     | 60 518            | 0.374µm               | 1.034µm                | `Galluccio+ 2022 <https://ui.adsabs.harvard.edu/abs/2022arXiv220612174G/abstract>`_ |
    +---------+-------------------+-----------------------+------------------------+-------------------------------------------------------------------------------------+
    | DR4     | 100 608           | 0.360µm               | 1.010µm                | Gaia Collaboration                                                                  |
    +---------+-------------------+-----------------------+------------------------+-------------------------------------------------------------------------------------+


  .. tab-item:: Attributes

    .. important::
        The Gaia DR3 spectra show artifical reddening towards the UV. ``classy``
        automatically applies the correction proposed by `Tinaut-Ruano+ 2023
        <https://arxiv.org/abs/2301.02157>`_ to the DR3 spectra. No correction
        is applied to the DR4 spectra.

    The following attributes are copied from the Gaia archive and added to each spectrum.
    See `Galluccio+ 2022 <https://ui.adsabs.harvard.edu/abs/2022arXiv220612174G/abstract>`_ for details.

    +------------------------------+-------------------------------------------------------------------------+
    | Attribute                    | Description                                                             |
    +------------------------------+-------------------------------------------------------------------------+
    | ``wavelength``               | Wavelength of observation (same as ``wave``).                           |
    +------------------------------+-------------------------------------------------------------------------+
    | ``reflectance_spectrum``     | Reflectance values (same as ``refl``).                                  |
    +------------------------------+-------------------------------------------------------------------------+
    | ``reflectance_spectrum_err`` | Reflectance error values (same as ``refl_err``).                        |
    +------------------------------+-------------------------------------------------------------------------+
    | ``flag``                     | Photometric quality flag ( ``0`` = good, ``1`` = mediore, ``2`` = bad). |
    +------------------------------+-------------------------------------------------------------------------+
    | ``source_id``                | Gaia source ID.                                                         |
    +------------------------------+-------------------------------------------------------------------------+
    | ``number_mp``                | Number of target asteroid.                                              |
    +------------------------------+-------------------------------------------------------------------------+
    | ``solution_id``              | Gaia solution ID.                                                       |
    +------------------------------+-------------------------------------------------------------------------+
    | ``denomination``             | Denomination of target asteroid.                                        |
    +------------------------------+-------------------------------------------------------------------------+
    | ``nb_samples``               | DR3 only.                                                               |
    +------------------------------+-------------------------------------------------------------------------+
    | ``num_of_spectra``           | Number of individual spectra averaged here.                             |
    +------------------------------+-------------------------------------------------------------------------+
