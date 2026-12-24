from engine import *
import unittest,tempfile,os

class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(dir=Path.cwd());self.addCleanup(t.cleanup)
        self.d=Path(t.name)/'inbox';self.d.mkdir()
        self.h=History(Path(t.name)/'journal');self.addCleanup(self.h.db.close)
    def put(self,name,content=b'abc'):
        p=self.d/name;p.parent.mkdir(exist_ok=True);p.write_bytes(content);return p
    def plan(self,*a,**kw):return scan(self.d,*a,**kw)[0]
    def run_items(self,items,n=1):self.assertEqual(self.h.apply(self.d,items)[0],n)
    def test_types(self):self.assertGreater(len(TYPES),100)
    def test_preview(self):
        p=self.put('मेरी फाइल.PNG');r=self.plan()[0];self.assertEqual(r.category,'Pictures');self.assertTrue(p.exists());self.assertFalse(r.dst.parent.exists())
    def test_collision(self):
        p=self.put('Documents/test.pdf',b'old');self.put('test.pdf');r=self.plan()
        self.run_items(r);self.assertEqual(p.read_bytes(),b'old');self.assertEqual(r[0].dst.name,'test (2).pdf')
    def test_change(self):
        p=self.put('X.jpg');r=self.plan();p.write_bytes(b'newer');self.run_items(r,0)
    def test_duplicate(self):
        a=self.put('a.txt');b=self.put('b.jpg');self.put('c.txt',b'xyz')
        r=self.plan('Duplicates');self.assertEqual(len(r),1);self.run_items(r);self.assertTrue(a.exists());self.assertFalse(b.exists());self.run_items(self.h.history(self.d));self.assertTrue(b.exists())
    def test_original_changed(self):
        a=self.put('a.txt');self.put('b.jpg');r=self.plan('Duplicates');a.write_bytes(b'xyz');self.run_items(r,0)
    def test_history(self):
        a=self.put('a.txt');b=self.put('b.jpg');self.run_items(self.plan(),2)
        self.run_items(self.h.history(self.d)[:1]);self.assertEqual(len(self.h.history(self.d)),1);self.run_items(self.h.history(self.d));self.assertTrue(a.exists() and b.exists())
    def test_conflict_undo(self):
        a=self.put('a.txt');self.run_items(self.plan());a.write_bytes(b'new');self.run_items(self.h.history(self.d),0)
    def test_hash_undo(self):
        self.put('a.txt');r=self.plan();self.run_items(r);p=r[0].dst;s=p.stat();p.write_bytes(b'xyz');os.utime(p,ns=(s.st_atime_ns,s.st_mtime_ns));self.run_items(self.h.history(self.d),0)
    def test_custom(self):
        self.put('invoice.pdf');self.assertEqual(self.plan(custom='Invoice*=Work')[0].category,'Work')
    def test_bad_rule(self):
        for x in ('*.pdf=../bad','*=CON','*=d:/x','*=x.'):
            with self.assertRaises(ValueError):rules(x)
    def test_skip(self):
        for n in ('x.crdownload','x.bat','~x.doc','.x.jpg','y.ini','private.pdf'):self.put(n)
        self.assertFalse(self.plan(exclude='private*'))
    def test_rename(self):
        self.put('a.txt');r=self.plan('Rename',prefix='Work');self.run_items(r);self.assertTrue((self.d/'Work-001.txt').exists())
    def test_modes(self):
        self.put('a.txt')
        for mode in ('Size','Extension','Year / Month'):
            self.run_items(self.plan(mode));self.run_items(self.h.history(self.d))
    def test_interrupt(self):
        self.put('a.txt');self.run_items(self.plan());self.h.state(1,'pending');self.run_items(self.h.history(self.d))
    def test_race(self):
        self.put('a.txt');r=self.plan();p=self.put('Documents/a.txt',b'other');self.run_items(r,0);self.assertEqual(p.read_bytes(),b'other')
    def test_root(self):
        with self.assertRaises(ValueError):check_root(Path.cwd().anchor)
    def test_path_escape(self):
        self.put('a.txt');r=self.plan();r[0].dst=self.d/'..'/'bad';self.run_items(r,0)
    def test_link(self):
        self.put('real.pdf')
        try:(self.d/'Documents').symlink_to(self.d.parent,target_is_directory=True)
        except OSError:self.skipTest('Symlink permission')
        self.assertFalse(self.plan())
if __name__=='__main__':unittest.main()
