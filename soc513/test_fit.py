import unittest
from fit import fit


class Calibration(unittest.TestCase):
    def test_known_map(self):
        for k in (-.1,0,.12,.25):
            rows = []
            for x in (60,650,1150,1600,2240):
                for y in (40,650,1250):
                    dx,dy=x-1151.5,y-647.5
                    r=(dx*dx+dy*dy)/(1151.5**2+647.5**2)
                    s=(1+k*r)/(1+max(k,0))
                    rows.append((x,y,1151.5+s*dx,647.5+s*dy))
            if k>.20:
                self.assertRaises(ValueError,fit,rows)
            else:
                estimated,error=fit(rows)
                self.assertAlmostEqual(k,estimated)
                self.assertLess(error,.001)
            self.assertRaises(ValueError,fit,rows[:5])
