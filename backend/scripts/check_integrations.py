"""
manual check of the external integrations.

it sends real requests to alpha vantage and openai with the keys in config/.env,
so it is not part of the test suite. this script checks that:
1. the alpha vantage client works correctly
2. the openai client works correctly
3. technical indicators are calculated correctly
4. api keys are configured

run from backend/:
    python -m scripts.check_integrations
"""
import logging

from app.clients.alpha_vantage_client import AlphaVantageClient
from app.clients.openai_client import OpenAIClient
from app.ml.technical_indicators import TechnicalIndicators

# set up logging so we can see errors
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)


def check_alpha_vantage():
    """checks the alpha vantage client."""
    print("\n" + "="*32)
    print("CHECK 1: Alpha Vantage Client")
    print("="*32)

    try:
        with AlphaVantageClient() as client:
            # test quote
            print("\ngetting quote for AAPL...")
            quote = client.get_quote("AAPL")

            if quote:
                print("quote received:")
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


def check_openai():
    """checks the openai client."""
    print("\n" + "="*32)
    print("CHECK 2: OpenAI Client")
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
            print("analysis generated:")
            print(f"\n{analysis[:200]}...")
        else:
            print("could not generate analysis")

    except Exception as e:
        print(f"error: {e}")


def check_technical_indicators():
    """checks the technical indicators processor."""
    print("\n" + "="*32)
    print("CHECK 3: Technical Indicators")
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
            print("   moving averages:")
            for period, value in sorted(mas.items()):
                print(f"      MA{period}: ${value:.2f}")

        if indicators.get('volatility'):
            print(f"   volatility: {indicators['volatility']:.2f}%")

        if indicators.get('trend'):
            print(f"   trend: {indicators['trend']}")

    except Exception as e:
        print(f"error: {e}")


def main():
    """runs all checks."""
    print("\n" + "="*32)
    print("EXTERNAL INTEGRATION CHECKS")
    print("="*32)

    # check 1: alpha vantage
    check_alpha_vantage()

    # check 2: openai
    check_openai()

    # check 3: technical indicators
    check_technical_indicators()


if __name__ == "__main__":
    main()
