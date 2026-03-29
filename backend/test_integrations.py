"""
test script to verify external integrations.

this script checks that:
1. the alpha vantage client works correctly
2. the openai client works correctly
3. technical indicators are calculated correctly
4. api keys are configured

run from backend/:
    python test_integrations.py
"""
import logging

# set up logging so we can see errors
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

from app.clients.alpha_vantage_client import AlphaVantageClient
from app.clients.openai_client import OpenAIClient
from app.ml.technical_indicators import TechnicalIndicators


def test_alpha_vantage():
    """tests the alpha vantage client."""
    print("\n" + "="*32)
    print("TEST 1: Alpha Vantage Client")
    print("="*32)

    try:
        with AlphaVantageClient() as client:
            # test quote
            print("\ngetting quote for AAPL...")
            quote = client.get_quote("AAPL")

            if quote:
                print(f"quote received:")
                print(f"   symbol: {quote['symbol']}")
                print(f"   price: ${quote['price']:.2f}")
                print(f"   volume: {quote['volume']:,}")
                print(f"   change: {quote['change_percent']}")
            else:
                print("could not get quote (check api key)")

            # test search
            print("\nsearching 'Apple'...")
            results = client.search_symbol("Apple")

            if results:
                print(f"found {len(results)} results:")
                for i, result in enumerate(results[:3], 1):
                    print(f"   {i}. {result['symbol']} - {result['name']}")
            else:
                print("no results found")

    except ValueError as e:
        print(f"error: {e}")
        print("   check that ALPHA_VANTAGE_API_KEY is set in config/.env")
    except Exception as e:
        print(f"unexpected error: {e}")


def test_openai():
    """tests the openai client."""
    print("\n" + "="*32)
    print("TEST 2: OpenAI Client")
    print("="*32)

    try:
        client = OpenAIClient()

        if not client.is_available():
            print("openai client not available")
            print("   check that OPENAI_API_KEY is set in config/.env")
            return

        print("\ngenerating test analysis...")
        prompt = """
        Analiza brevemente el siguiente indicador técnico:
        - RSI: 65
        - Tendencia: Alcista

        Proporciona un análisis de 50 palabras máximo.
        """

        analysis = client.generate_analysis(prompt, max_completion_tokens=500)

        if analysis:
            print(f"analysis generated:")
            print(f"\n{analysis[:200]}...")
        else:
            print("could not generate analysis")

    except Exception as e:
        print(f"error: {e}")


def test_technical_indicators():
    """tests the technical indicators processor."""
    print("\n" + "="*32)
    print("TEST 3: Technical Indicators")
    print("="*32)

    try:
        # sample prices (30 days, most recent first)
        prices = [
            150.25, 149.80, 151.20, 148.90, 149.50,
            148.75, 150.00, 151.50, 152.25, 151.00,
            150.50, 149.25, 148.80, 150.10, 151.75,
            152.00, 151.25, 150.75, 149.90, 150.50,
            151.00, 150.25, 149.75, 150.50, 151.25,
            150.80, 149.90, 150.25, 151.00, 150.50
        ]

        print(f"\ncalculating indicators for {len(prices)} days of prices...")

        # calculate all indicators
        indicators = TechnicalIndicators.calculate_all_indicators(prices)

        print("\nindicators calculated:")

        if indicators.get('rsi'):
            print(f"   RSI (14): {indicators['rsi']:.2f}")

        if indicators.get('macd'):
            macd = indicators['macd']
            print(f"   MACD: {macd['macd']:.2f}")
            print(f"   Signal: {macd['signal']:.2f}")
            print(f"   Histogram: {macd['histogram']:.2f}")

        if indicators.get('moving_averages'):
            mas = indicators['moving_averages']
            print(f"   moving averages:")
            for period, value in sorted(mas.items()):
                print(f"      MA{period}: ${value:.2f}")

        if indicators.get('volatility'):
            print(f"   volatility: {indicators['volatility']:.2f}%")

        if indicators.get('trend'):
            print(f"   trend: {indicators['trend']}")

    except Exception as e:
        print(f"error: {e}")


def main():
    """runs all tests."""
    print("\n" + "="*32)
    print("EXTERNAL INTEGRATION TESTS")
    print("="*32)

    # test 1: alpha vantage
    test_alpha_vantage()

    # test 2: openai
    test_openai()

    # test 3: technical indicators
    test_technical_indicators()


if __name__ == "__main__":
    main()
