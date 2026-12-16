import unittest
from evidence10 import sqlite3,np,plane,SCHEMA

class TestIndex(unittest.TestCase):
    def test_wrong_project(self):
        db=sqlite3.connect(':memory:')
        db.executescript(SCHEMA)
        db.execute("insert into objects(project,id) values('v5','wall'),('dev','window')")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("insert into edges values('dev','window','host','wall')")
        db.close()

    def test_plane(self):
        r=plane(np.array([[0,1,0],[0,0,0],[0,0,1],[0,1,1]]))
        self.assertAlmostEqual(abs(r['normal'][0]),1)

    def test_line(self):
        with self.assertRaises(ValueError):plane(np.arange(12).reshape(4,3))
