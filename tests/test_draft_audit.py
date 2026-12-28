import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from draft_audit import load_audit,audit_view,FILE
class DraftAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.a=load_audit()
    def test_coverage(self):
        self.assertEqual(len(self.a),129)
        self.assertEqual(len(audit_view(self.a,scope="Changed selections")),86)
    def test_gains_losses(self):
        self.assertEqual(len(audit_view(self.a,scope="Challenger event gains")),11)
        self.assertEqual(len(audit_view(self.a,scope="Challenger event losses")),9)
    def test_examples(self):
        q=audit_view(self.a,2024,"RB","Challenger event gains")
        self.assertIn("Chase Brown",q.name_role.tolist())
        self.assertIn("Zack Moss",q.name_adp.tolist())
        self.assertIn("Justin Jefferson",audit_view(self.a,2020,"WR","Challenger event losses").name_adp.tolist())
    def test_bad_file(self):
        with TemporaryDirectory() as t:
            f=Path(t)/"audit.csv";f.write_bytes(FILE.read_bytes()+b"\n")
            with self.assertRaises(ValueError):load_audit(f)
if __name__=="__main__":unittest.main()
