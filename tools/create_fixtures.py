"""Compatibility entry point for importing authentic preview records.

This no longer manufactures synthetic geographic features. See
import_pipeline_data.py for source selection and provenance rules.
"""

from import_pipeline_data import main


if __name__ == "__main__":
    main()
