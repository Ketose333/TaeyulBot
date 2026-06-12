



    prefix = f"{year:04d}-{month:02d}-"
    daily: list[tuple[str, int]] = []

    for date_str, entry in sorted(history.items()):
        if not date_str.startswith(prefix):
            continue
        rankings = entry.get("rankings", [])
        if sign in rankings:
            daily.append((date_str, rankings.index(sign) + 1))

    if not daily:
        return {
            "sign": sign,
            "year": year,
            "month": month,
            "total_days": 0,
            "avg_rank": None,
            "rank_1_count": 0,
            "rank_12_count": 0,
            "daily": [],
        }

    ranks = [r for _, r in daily]

    return {
        "sign": sign,
        "year": year,
        "month": month,
        "total_days": len(daily),
        "start_day": daily[0][0],
        "end_day": daily[-1][0],
        "avg_rank": round(sum(ranks) / len(ranks), 1),
        "rank_1_count": ranks.count(1),
        "rank_12_count": ranks.count(12),
        "daily": daily,
    }
