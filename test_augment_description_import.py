import unittest

from scripts.import_augment_descriptions import extract_augment_descriptions


class AugmentDescriptionImportTests(unittest.TestCase):
    def test_extracts_french_text_case_insensitively_and_cleans_tooltip_markup(self):
        metadata = {
            "Maps/ModeSpecificData/Augments/Test": {
                "__type": "AugmentData",
                "AugmentPlatformId": 1001,
                "DescriptionTra": "Cherry_Test_Tooltip",
            },
            "Maps/ModeSpecificData/Augments/NotAnAugment": {
                "__type": "SpellObject",
                "AugmentPlatformId": 1002,
                "DescriptionTra": "Cherry_Test_Tooltip",
            },
        }
        stringtable = {
            "entries": {
                "cherry_test_tooltip": (
                    "<mainText>Gagnez @MovementSpeed@ vitesse.&nbsp;<br>"
                        "Résistez à @SlowResist*100@ ralentissement. "
                        "Utilisez {{SpellName}}.</mainText>"
                ),
            },
        }

        self.assertEqual(
            extract_augment_descriptions(metadata, stringtable),
            {
                "1001": (
                    "Gagnez [valeur] vitesse.\n"
                    "Résistez à [valeur] ralentissement. Utilisez [nom]."
                ),
            },
        )


if __name__ == "__main__":
    unittest.main()
