import unittest
from engine import prepare, score, forecast, sample


class TestEngine(unittest.TestCase):
    def test_demo(self):
        df = prepare(sample())
        result = score(df)
        self.assertTrue(result.iloc[-1].flagged)
        self.assertEqual(result.iloc[-1].category, "Dining")
        self.assertGreater(forecast(df)[1], 0)
        self.assertIsNone(forecast(df.head(40))[1])

    def test_sign(self):
        raw = sample()
        raw.amount *= -1
        self.assertEqual(len(prepare(raw, True)), len(raw))
        with self.assertRaises(ValueError):
            prepare(raw)

    def test_currency(self):
        raw = sample()
        raw["currency"] = "USD"
        raw.loc[0, "currency"] = "GBP"
        self.assertEqual(len(prepare(raw)), len(raw) - 1)

    def test_retail_and_backtest(self):
        from engine import read_file, backtest
        from pathlib import Path

        df = prepare(read_file(Path("examples/retail.csv")), currency="GBP")
        self.assertEqual(len(df), 15826)
        months, _ = forecast(df)
        test = backtest(months)
        self.assertEqual(len(test), 5)
        months.iloc[-1] *= 10
        self.assertEqual(test.ridge.iloc[-1], backtest(months).ridge.iloc[-1])
