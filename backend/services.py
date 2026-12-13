"""컨테이너 하나가 맡는 API 목록. SERVICE 값 -> (코드 폴더, 메서드, 경로)"""
TEAM, CITY = "team-api", "city-api"

SERVICES = {
    "team-signup": (TEAM, "POST", "/api/auth/signup"),
    "team-login": (TEAM, "POST", "/api/auth/login"),
    "team-me": (TEAM, "GET", "/api/auth/me"),
    "team-bookmarks": (TEAM, "GET", "/api/users/bookmarks"),
    "team-bookmark-toggle": (TEAM, "POST", "/api/users/bookmarks/toggle"),
    "team-route": (TEAM, "POST", "/api/route-recommend"),
    "team-places-live": (TEAM, "GET", "/api/places/live"),
    "team-place-detail": (TEAM, "GET", "/api/places/{area_cd}"),
    "team-search": (TEAM, "GET", "/api/search"),
    "team-main-feed": (TEAM, "GET", "/api/portal/main-feed"),
    "team-nearby": (TEAM, "GET", "/api/attractions/nearby"),
    "team-place-articles": (TEAM, "GET", "/api/places/{area_cd}/articles"),
    "team-click": (TEAM, "POST", "/api/events"),
    "team-hourly": (TEAM, "GET", "/api/places/{area_cd}/hourly"),
    "team-subway": (TEAM, "GET", "/api/places/{area_cd}/subway"),
    "city-explore": (CITY, "GET", "/api/explore"),
    "city-commerce": (CITY, "GET", "/api/commerce_categories"),
    "city-events": (CITY, "GET", "/api/events"),
    "city-articles": (CITY, "GET", "/api/articles"),
    "city-img": (CITY, "GET", "/api/img"),
    "city-tokens": (CITY, "GET", "/api/tokens"),
    "city-route-usage": (CITY, "POST", "/api/route_usage"),
    "city-transit": (CITY, "GET", "/api/transit_info"),
}

PORTS = {TEAM: 8000, CITY: 8001}

# 시작할 때 MariaDB 에 city_tokens 표를 만드는 서비스
NEEDS_TOKEN_TABLE = {"city-tokens", "city-route-usage"}
