import os, tempfile, unittest
os.environ['TALENTORBIT_DB'] = os.path.join(tempfile.gettempdir(),'talentorbit-test.db')
try: os.remove(os.environ['TALENTORBIT_DB'])
except FileNotFoundError: pass
import app

class TalentOrbitTests(unittest.TestCase):
    def setUp(self): app.init_db()
    def test_resume_parser(self): self.assertIn('python', app.parse_resume('Python, SQL and PyTorch projects'))
    def test_import_preserves_unverified_status(self):
        self.assertEqual(app.import_csv('company,title,status,india_eligible,source_url\nAcme,ML Intern,lead,unknown,https://example.com\n','test.csv'),1)
        r=app.db().execute('SELECT status,india_eligible FROM opportunities').fetchone(); self.assertEqual((r['status'],r['india_eligible']),('lead','unknown'))
    def test_rank_rewards_matching_skills(self):
        p={'skills':'python, sql','resume_text':''}; r={'required_skills':'python, pytorch','remote':'yes'}; score,gaps=app.rank(p,r); self.assertGreater(score,50); self.assertEqual(gaps,['pytorch'])
if __name__=='__main__': unittest.main()
