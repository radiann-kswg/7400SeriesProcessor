import unittest

import digit_review as digit


class DigitReview(unittest.TestCase):
    def test_pinout(self):
        pins = digit.standard()
        self.assertEqual(pins, {1:"V12C",23:"GND",24:"GND",12:"GNDS",13:"V12S"})
        self.assertNotIn(2,pins)

    def test_light(self):
        self.assertLess(digit.current(200,.05,15000,.05)["margin"],0)
        c = digit.current(226,.01,22000,.01)
        self.assertLess(c["short"],24)
        self.assertGreater(c["margin"],0)
        self.assertLess(digit.current(226,.01,22000,.01,ctr=.17)["margin"],0)
        self.assertLess(c["nominal"],1.4)

    def test_open(self):
        self.assertEqual(digit.open_bcd(),(512,256,120,80,56))
        self.assertEqual(digit.parity(),(128,640,320))
