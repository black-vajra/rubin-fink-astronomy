import unittest
from recurring_objects import diagnostic_clear, controlled_bands, band_results, separation, DIAGNOSTIC_FLAGS
from recurrence_briefing import render

def row(flux, epoch=100, flag=False):
    return {"band":"r","visit":str(flux),"psfFlux":flux,"psfFluxErr":1.0,
            "snr":abs(flux),"templateMjdMean":epoch,
            "flags":dict({k: False for k in DIAGNOSTIC_FLAGS}, isNegative=(flux<0), pixelFlags_cr=flag)}

class TestRecurrence(unittest.TestCase):
    def test_negative_and_flags(self):
        self.assertTrue(diagnostic_clear(row(-1)))
        self.assertFalse(diagnostic_clear(row(2, flag=True)))
        self.assertFalse(diagnostic_clear({"flags":{}}))
        self.assertEqual(band_results([row(-1),row(1)])["r"]["descriptive_reduced_chi2"],2)
    def test_template_groups(self):
        r=controlled_bands([row(-1),row(1),row(100,101),row(40,flag=True),row(5,None)])
        self.assertEqual(len(r),2)
        self.assertEqual(r[0]["diagnostic_subset"]["uncertainty_eligible"],2)
        self.assertIsNone(r[1]["diagnostic_subset"]["descriptive_reduced_chi2"])
    def test_spherical_wrap(self):
        self.assertAlmostEqual(separation({"ra":359.999,"dec":0},{"ra":0.001,"dec":0}),7.2,places=5)
    def test_unavailable_render(self):
        self.assertIn("- Reason: missing",render({"status":"UNAVAILABLE","reason":"missing"}))

if __name__=="__main__":
    unittest.main()
