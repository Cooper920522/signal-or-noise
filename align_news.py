# align_news.py
import sqlite3
from datetime import datetime, time
from zoneinfo import ZoneInfo

from config import DB_PATH

NY = ZoneInfo("America/New_York")
MARKET_CLOSE = time(16, 0)    # 美股收盤時間（美東）
CALENDAR_TICKER = "QQQ"       # 用它的股價日期當作交易日行事曆


def load_trading_days(conn):
    """從 prices 表取出所有交易日，由舊到新排列"""
    rows = conn.execute(
        "SELECT date FROM prices WHERE ticker = ? ORDER BY date",
        (CALENDAR_TICKER,),
    ).fetchall()
    return [r[0] for r in rows]


def assign_trade_date(published_at, trading_days):
    """回傳這則新聞歸屬的交易日；還無法判斷時回傳 None"""
    ny_time = datetime.fromisoformat(published_at).astimezone(NY)
    day = ny_time.date().isoformat()            # 美東日期，例如 "2026-11-27"
    before_close = ny_time.time() <= MARKET_CLOSE

    for d in trading_days:
        if d > day or (d == day and before_close):
            return d
    return None


def main():
    conn = sqlite3.connect(DB_PATH)

    # news 表還沒有 trade_date 欄位的話，就加上去
    columns = [r[1] for r in conn.execute("PRAGMA table_info(news)")]
    if "trade_date" not in columns:
        conn.execute("ALTER TABLE news ADD COLUMN trade_date TEXT")

    trading_days = load_trading_days(conn)

    # 只處理還沒對齊、而且有發布時間的新聞
    rows = conn.execute(
        """SELECT id, ticker, published_at FROM news
            WHERE trade_date IS NULL AND published_at IS NOT NULL"""
    ).fetchall()

    updated = 0
    for news_id, ticker, published_at in rows:
        trade_date = assign_trade_date(published_at, trading_days)
        if trade_date:
            conn.execute(
                "UPDATE news SET trade_date = ? WHERE id = ? AND ticker = ?",
                (trade_date, news_id, ticker),
            )
            updated += 1

    conn.commit()
    conn.close()
    print(f"align: {updated}/{len(rows)} news assigned a trade date")


if __name__ == "__main__":
    main()