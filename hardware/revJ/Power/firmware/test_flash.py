import unittest
from unittest.mock import Mock
from flash import choose,check,IMAGE,IntelHex,program
class Tests(unittest.TestCase):
    port=(0x10c4,0xea60)
    def test_existing(self):self.assertIsNone(choose({'COM2':self.port},{'COM2':self.port}))
    def test_detect(self):self.assertEqual(choose({},{'COM2':self.port}),'COM2')
    def test_old_adapter(self):self.assertRaises(ValueError,choose,{},{"COM2":(0x1a86,0x7523)})
    def test_unknown(self):self.assertRaises(ValueError,choose,{},{'COM2':(0,0)})
    def test_duplicate(self):self.assertRaises(ValueError,choose,{},{'COM2':self.port,'COM3':self.port})
    def test_hex(self):
        check(IMAGE.read_bytes())
        self.assertEqual(IntelHex(str(IMAGE)).segments(),[(0,970)])
        self.assertRaises(ValueError,check,b'bad')
    def test_wrong_part(self):
        m=Mock();m.read_device_id.return_value=bytes(3)
        self.assertRaises(ValueError,program,m,IMAGE)
        m.erase.assert_not_called()
    def test_program(self):
        m=Mock();m.read_device_id.return_value=bytes.fromhex('27921E')
        m.verify_hex.return_value=True;program(m,IMAGE)
        self.assertEqual([c[0] for c in m.method_calls],['read_device_id','erase','write_hex_to_target','verify_hex'])
    def test_verify_failure(self):
        m=Mock();m.read_device_id.return_value=bytes.fromhex('27921E')
        m.verify_hex.return_value=False;self.assertRaises(RuntimeError,program,m,IMAGE)
if __name__=='__main__':unittest.main()
