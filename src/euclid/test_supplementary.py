import unittest
from euclid_supplementary import counts, validate
class BatchTest(unittest.TestCase):
 def test_counts(self):
  ids=['-123','-456']; expected=counts(b'object_id,row_count\n-123,2\n',ids)
  self.assertEqual(len(validate(b'object_id,x\n-123,a\n-123,b\n',ids,expected)),2)
  with self.assertRaises(ValueError): validate(b'object_id,x\n-123,a\n',ids,expected)
  with self.assertRaises(ValueError): validate(b'object_id,x\n-123,a\n-456,b\n',ids,expected)
 def test_empty(self):
  self.assertEqual(validate(b'object_id,x\n',['-123'],counts(b'object_id,row_count\n',['-123'])),[])
 def test_bad_count(self):
  with self.assertRaises(ValueError): counts(b'object_id,row_count\n-123,1\n-123,2\n',['-123'])
