export interface NewsItem {
  headline: string
  source: string
  url: string
  published_at: string
  sentiment_score: number | null
  sentiment_label: string | null
}

export interface SentimentResponse {
  symbol: string
  overall_score: number
  overall_label: string
  news_count: number
  items: NewsItem[]
  data_source: "finnhub_live" | "local_json" | "parquet_cache" | "empty"
  as_of_date: string | null
}
