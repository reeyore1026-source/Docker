import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

// 사진은 외부 주소 대신 프로젝트의 public/images/ 에 넣은 파일을 씁니다 (파일이 없으면 글자 배경 이미지로 대체)
const VS_IMAGES = {
  gyeongbokgungHero: "/images/gyeongbokgung.jpg",
  christmasFestival: "/images/christmas.jpg",
  cheonggyeMedia: "/images/cheonggye.jpg",
  insadongExhibit: "/images/insadong.jpg",
  autumnFesta: "/images/autumn.jpg",
  hongdae: "/images/hongdae.jpg",
  seongsu: "/images/seongsu.jpg",
  seochon: "/images/seochon.jpg",
  namsan: "/images/namsan.jpg",
  myeongdong: "/images/myeongdong.jpg",
  yeouidoHangang: "/images/yeouido.jpg",
};

function makeSafeBase64Svg(title, subtitle, bg1 = "#1e3a8a", bg2 = "#0f172a") {
  const safeTitle = String(title || "서울 명소").replace(/[<>&"']/g, "");
  const safeSub = String(subtitle || "지금 가도 돼?").replace(/[<>&"']/g, "");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="800" height="450" viewBox="0 0 800 450">
    <defs>
      <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="${bg1}"/>
        <stop offset="100%" stop-color="${bg2}"/>
      </linearGradient>
    </defs>
    <rect width="800" height="450" fill="url(#g)"/>
    <circle cx="680" cy="90" r="65" fill="#ffffff" fill-opacity="0.08"/>
    <circle cx="110" cy="380" r="95" fill="#ffffff" fill-opacity="0.05"/>
    <text x="48" y="210" fill="#ffffff" font-size="32" font-weight="700" font-family="sans-serif">${safeTitle}</text>
    <text x="48" y="255" fill="#cbd5e1" font-size="18" font-family="sans-serif">${safeSub}</text>
  </svg>`;
  const base64 = window.btoa(unescape(encodeURIComponent(svg)));
  return `data:image/svg+xml;base64,${base64}`;
}

// '역'이 들어간 명소 이름인지 (예: 강남역, 홍대입구역(2호선), 서울역 일대)
const isStationName = (t) => /역(?:\(|\s|$)/.test(String(t || ""));

// 한국 지하철 느낌의 대체 이미지: 역 이름 판 + 객차 + 승강장
function makeSubwaySvg(title, subtitle) {
  const name = String(title || "역").replace(/\([^)]*\)/g, "").replace(/[<>&"']/g, "").trim();
  const sub = String(subtitle || "").replace(/[<>&"']/g, "");
  const line = "#00a84d";
  let cars = "";
  for (let c = 0; c < 3; c++) {
    const x0 = 40 + c * 240;
    cars += `<rect x="${x0}" y="170" width="232" height="150" rx="14" fill="#f3f4f6" stroke="#9ca3af" stroke-width="2"/>
      <rect x="${x0}" y="262" width="232" height="16" fill="${line}"/>
      <rect x="${x0}" y="280" width="232" height="8" fill="#1d4ed8" fill-opacity="0.85"/>
      <rect x="${x0 + 12}" y="192" width="60" height="52" rx="6" fill="#93c5fd" stroke="#6b7280" stroke-width="2"/>
      <rect x="${x0 + 86}" y="186" width="32" height="104" rx="4" fill="#cbd5e1" stroke="#6b7280" stroke-width="2"/>
      <rect x="${x0 + 122}" y="186" width="32" height="104" rx="4" fill="#cbd5e1" stroke="#6b7280" stroke-width="2"/>
      <rect x="${x0 + 92}" y="200" width="20" height="40" rx="3" fill="#93c5fd"/>
      <rect x="${x0 + 128}" y="200" width="20" height="40" rx="3" fill="#93c5fd"/>
      <rect x="${x0 + 168}" y="192" width="52" height="52" rx="6" fill="#93c5fd" stroke="#6b7280" stroke-width="2"/>`;
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="800" height="450" viewBox="0 0 800 450">
    <rect width="800" height="450" fill="#e5e7eb"/>
    <rect y="0" width="800" height="150" fill="#d1d5db"/>
    <rect x="230" y="26" width="340" height="96" rx="10" fill="#ffffff" stroke="#111827" stroke-width="3"/>
    <circle cx="282" cy="74" r="26" fill="${line}"/>
    <text x="282" y="84" fill="#ffffff" font-size="28" font-weight="700" text-anchor="middle" font-family="sans-serif">2</text>
    <text x="440" y="84" fill="#111827" font-size="38" font-weight="700" text-anchor="middle" font-family="sans-serif">${name}</text>
    ${cars}
    <rect x="30" y="316" width="740" height="14" rx="3" fill="#374151"/>
    <rect y="338" width="800" height="12" fill="#facc15"/>
    <rect y="350" width="800" height="100" fill="#9ca3af"/>
    <text x="40" y="408" fill="#ffffff" font-size="20" font-family="sans-serif">${sub || "지금 가도 돼?"}</text>
  </svg>`;
  return `data:image/svg+xml;base64,${window.btoa(unescape(encodeURIComponent(svg)))}`;
}

// 외부 사진 주소 정리: https 페이지에서 막히는 http 를 https 로, //주소·&amp; 정리
const normImg = (u) => {
  if (!u) return "";
  let s = String(u).trim().replace(/&amp;/g, "&");
  if (s.startsWith("//")) s = `https:${s}`;
  if (s.startsWith("http://") && typeof window !== "undefined" && window.location.protocol === "https:") s = `https://${s.slice(7)}`;
  return s;
};

function SpotImage({ src, title, subtitle, accent = "#1e3a8a", style }) {
  const fallback = useMemo(
    () => (isStationName(title) ? makeSubwaySvg(title, subtitle) : makeSafeBase64Svg(title, subtitle, accent)),
    [title, subtitle, accent]
  );
  const direct = normImg(src);
  const external = /^https?:\/\//.test(direct);
  const [stage, setStage] = useState(0); // 0 직접 열기 → 1 우리 서버 경유 → 2 대체 이미지
  useEffect(() => { setStage(0); }, [direct]);
  const current = !direct || stage >= 2 ? fallback : stage === 1 ? `/city-api/img?u=${encodeURIComponent(direct)}` : direct;
  return (
    <img
      src={current}
      alt={title}
      referrerPolicy="no-referrer"
      loading="lazy"
      decoding="async"
      style={style}
      onError={() => {
        if (current === fallback) return;
        setStage((s) => (s === 0 && external ? 1 : 2));
      }}
    />
  );
}

const KEYWORD_SUBITEMS = ["혼잡도", "연령", "날씨", "기사", "상권"];
// 키워드마다 따로 보이는 필터 버튼 (상권은 데이터에 나온 업종대로 동적으로 추가)
const keywordChips = (sub, comm = []) => {
  if (sub === "연령")
    return [[10, "10대가 선호하는 장소"], [20, "20대가 선호하는 장소"], [30, "30대가 선호하는 장소"], [40, "40대가 선호하는 장소"], [50, "50대가 선호하는 장소"], [60, "60대 이상이 선호하는 장소"]].map(([k, label]) => ({ id: `AGE_${k}`, label }));
  if (sub === "날씨" || sub === "기사") return []; // 버튼 없이 아래 안내 문구만 표시
  if (sub === "상권") return comm.length ? comm : [{ id: "ALL", label: "활발한 상권" }];
  return [{ id: "ALL", label: "전체 보기" }, { id: "CONGESTION_HIGH", label: "혼잡도 높은 지역" }, { id: "CONGESTION_LOW", label: "혼잡도 낮은 지역" }];
};
// 버튼이 없는 키워드의 안내 문구
const KEYWORD_NOTES = { 날씨: "지금 날씨가 좋은 장소를 추천해드려요", 기사: "기사가 나온 명소를 추천해드려요" };
const defaultFilterFor = (sub) => ({ 연령: "AGE_10", 날씨: "WEATHER_GOOD", 기사: "ARTICLE" }[sub] || "ALL");
// 테마별 소개: 위쪽 = 장소 유형, 아래쪽 = 그 유형에서 고를 수 있는 정렬/한정 (서울시 실시간 도시데이터 목록 화면 참고)
const THEME_SUBITEMS = ["전체보기", "고궁·문화유산", "공원", "관광특구", "발달상권", "인구밀집지역"];
const themeSortOptions = (cat) => {
  const base = ["혼잡도 높은 순", "혼잡도 낮은 순", "가나다 순"];
  if (cat === "고궁·문화유산" || cat === "공원") base.push("날씨 적합");
  if (["관광특구", "발달상권", "인구밀집지역"].includes(cat)) base.push("활발한 상권");
  return base.map((id) => ({ id, label: id }));
};

const VISITSEOUL_UPCOMING = [
  {
    id: "up-1",
    category: "행사·축제",
    title: "대한민국 성탄축제",
    period: "2026.11.16 ~ 2026.12.31",
    place: "청계천 · 서울광장 일대",
    imageUrl: VS_IMAGES.christmasFestival,
    url: "https://korean.visitseoul.net/events/",
  },
  {
    id: "up-2",
    category: "미디어아트",
    title: "청계천 미디어아트 <청계 소울 오션>",
    period: "2026.05.15 ~ 2026.12.31",
    place: "청계천 일대",
    imageUrl: VS_IMAGES.cheonggyeMedia,
    url: "https://korean.visitseoul.net/exhibition-events",
  },
  {
    id: "up-3",
    category: "전시",
    title: "인사도시유적전시관 기획전시 《다시 모은 조각들, 인사동의 시간》",
    period: "2026.11.17 ~ 2027.03.28",
    place: "종로구 인사도시유적전시관",
    imageUrl: VS_IMAGES.insadongExhibit,
    url: "https://korean.visitseoul.net/exhibition-events",
  },
  {
    id: "up-4",
    category: "공연·축제",
    title: "2026 서울어텀페스타 서울 가을 공연예술 축제",
    period: "2026.09.01 ~ 2026.11.29",
    place: "대학로센터 · 한강공원 일대",
    imageUrl: VS_IMAGES.autumnFesta,
    url: "https://korean.visitseoul.net/events/",
  },
];

const VISITSEOUL_TRAVEL_INFO = [
  {
    id: "info-1",
    tag: "역사·고궁 산책",
    title: "출발! 한양탐험대 & 경복궁·서촌 도보 코스",
    summary: "경복궁 돌담길과 서촌 한옥 골목을 따라 한양의 역사를 걷는 추천 코스입니다.",
    imageUrl: VS_IMAGES.gyeongbokgungHero,
    relatedSpotId: "gyeongbokgung",
    url: "https://korean.visitseoul.net/",
  },
  {
    id: "info-2",
    tag: "야간·전망 명소",
    title: "서울의 밤을 수놓는 남산·청계천 야경 스팟",
    summary: "도심 파노라마 전망과 연말 빛 조형물을 함께 즐길 수 있는 야간 여행 정보입니다.",
    imageUrl: VS_IMAGES.namsan,
    relatedSpotId: "namsan",
    url: "https://korean.visitseoul.net/",
  },
  {
    id: "info-3",
    tag: "트렌드·핫플",
    title: "성수·서울숲 팝업스토어와 도심 속 공원 힐링",
    summary: "감각적인 플래그십 스토어와 서울숲 산책로를 하루에 묶어 즐기는 로컬 가이드입니다.",
    imageUrl: VS_IMAGES.seongsu,
    relatedSpotId: "seongsu",
    url: "https://korean.visitseoul.net/",
  },
];

const VISITSEOUL_ARTICLES = [
  {
    id: "art-1",
    badge: "에디터스 픽",
    title: "서울 여행을 부탁해 — 역사와 문학이 숨 쉬는 골목 산책",
    summary: "지금의 서울을 있게 한 역사적인 장소와 문학 공간을 테마별로 엮은 기획 기사",
    imageUrl: VS_IMAGES.seochon,
    url: "https://korean.visitseoul.net/",
  },
  {
    id: "art-2",
    badge: "추천 여행지",
    title: "여행 에디터가 추천하는 진짜배기 서울 핫플 여행지",
    summary: "계절별 분위기와 로컬 상권 매력이 살아 있는 에디터 엄선 명소 가이드",
    imageUrl: VS_IMAGES.hongdae,
    url: "https://korean.visitseoul.net/",
  },
  {
    id: "art-3",
    badge: "시네마틱 서울",
    title: "을지로부터 창신동까지, 서울의 중심에서 찾은 영상미",
    summary: "레트로 골목과 현대적 감성이 교차하는 서울 도심 포토 스팟 소개",
    imageUrl: VS_IMAGES.myeongdong,
    url: "https://korean.visitseoul.net/",
  },
];

const ATTRACTIONS = [
  {
    id: "gyeongbokgung",
    name: "경복궁",
    district: "종로구",
    theme: "고궁/문화유산",
    keywords: ["혼잡도", "날씨", "기사"],
    congestionLevel: "보통",
    populationIndex: 54,
    preferredAges: ["20대", "30대", "40대+"],
    weatherTag: "맑음 · 경복궁 돌담길 산책 추천",
    commercialTag: "서촌·북촌 연계 문화상권",
    articleTitle: "[서울 기획] 고궁과 북촌을 잇는 도보 산책 코스",
    travelMinutesFromPrev: 12,
    summary: "조선 법궁의 중심이자 사계절 사진 명소로, 오전·해 질 녘 방문 만족도가 높습니다.",
    imageUrl: VS_IMAGES.gyeongbokgungHero,
    lat: 37.5796,
    lng: 126.977,
  },
  {
    id: "hongdae",
    name: "홍대입구(연남·홍대)",
    district: "마포구",
    theme: "발달상권",
    keywords: ["혼잡도", "연령", "상권"],
    congestionLevel: "혼잡",
    populationIndex: 88,
    preferredAges: ["10대", "20대"],
    weatherTag: "실내외 카페·공연 밀집",
    commercialTag: "트렌디 리테일·스트리트 상권",
    articleTitle: "[상권 리포트] 1020 체류시간이 가장 긴 서울 서북권 핫플",
    travelMinutesFromPrev: 18,
    summary: "10대와 20대 유동인구가 집중되는 대표 번화가로 저녁 시간대 혼잡도가 높습니다.",
    imageUrl: VS_IMAGES.hongdae,
    lat: 37.5572,
    lng: 126.9245,
  },
  {
    id: "seongsu",
    name: "성수카페거리·서울숲",
    district: "성동구",
    theme: "인구밀집구역",
    keywords: ["혼잡도", "연령", "상권", "기사"],
    congestionLevel: "혼잡",
    populationIndex: 82,
    preferredAges: ["20대", "30대"],
    weatherTag: "서울숲 공원 산책 + 팝업 투어",
    commercialTag: "플래그십 스토어·로스터리 상권",
    articleTitle: "[트렌드 분석] 2030 방문객이 몰리는 성수 일대 주말 동선",
    travelMinutesFromPrev: 22,
    summary: "팝업스토어와 감성 카페, 서울숲 녹지가 어우러져 주말 오후 매우 붐빕니다.",
    imageUrl: VS_IMAGES.seongsu,
    lat: 37.5445,
    lng: 127.056,
  },
  {
    id: "seochon",
    name: "서촌 한옥마을",
    district: "종로구",
    theme: "고궁/문화유산",
    keywords: ["혼잡도", "날씨", "연령"],
    congestionLevel: "여유",
    populationIndex: 29,
    preferredAges: ["20대", "30대"],
    weatherTag: "골목 산책·갤러리 투어 최적",
    commercialTag: "개성 있는 소규모 공방·서점",
    articleTitle: "[여유로운 서울] 붐비는 인파를 피해 걷는 서촌 골목길",
    travelMinutesFromPrev: 10,
    summary: "경복궁 서쪽에 자리한 한옥 골목으로 비교적 한적하게 산책하기 좋습니다.",
    imageUrl: VS_IMAGES.seochon,
    lat: 37.579,
    lng: 126.9705,
  },
  {
    id: "namsan",
    name: "남산서울타워·남산공원",
    district: "중구/용산구",
    theme: "공원",
    keywords: ["혼잡도", "날씨", "기사"],
    congestionLevel: "여유",
    populationIndex: 34,
    preferredAges: ["10대", "20대", "30대"],
    weatherTag: "전망·숲길 트레킹 쾌적",
    commercialTag: "남산 순환로·케이블카 연계",
    articleTitle: "[야경 명소] 서울 도심 파노라마를 한눈에 담는 남산 코스",
    travelMinutesFromPrev: 16,
    summary: "울창한 숲길과 서울 전경이 펼쳐지며 평일 낮이나 초저녁에 여유롭게 즐기기 좋습니다.",
    imageUrl: VS_IMAGES.namsan,
    lat: 37.5512,
    lng: 126.9882,
  },
  {
    id: "myeongdong",
    name: "명동 관광특구",
    district: "중구",
    theme: "관광특구",
    keywords: ["혼잡도", "상권", "기사"],
    congestionLevel: "혼잡",
    populationIndex: 91,
    preferredAges: ["20대", "30대", "40대+"],
    weatherTag: "야시장·쇼핑거리 활기",
    commercialTag: "K-뷰티·면세·길거리 음식 특구",
    articleTitle: "[관광특구 현안] 외국인 관광객 회복세 속 명동 실시간 밀집도",
    travelMinutesFromPrev: 14,
    summary: "서울 대표 관광특구로 쇼핑·미식 수요가 몰려 실시간 혼잡도가 높게 나타납니다.",
    imageUrl: VS_IMAGES.myeongdong,
    lat: 37.5636,
    lng: 126.9826,
  },
  {
    id: "hangang_yeouido",
    name: "여의도한강공원",
    district: "영등포구",
    theme: "공원",
    keywords: ["날씨", "연령", "혼잡도"],
    congestionLevel: "보통",
    populationIndex: 58,
    preferredAges: ["10대", "20대", "30대"],
    weatherTag: "강바람·피크닉·자전거 추천",
    commercialTag: "한강 편의점·피크닉 대여 상권",
    articleTitle: "[주말 나들이] 1030 피크닉 성지 여의도한강공원 쾌적 시간대",
    travelMinutesFromPrev: 20,
    summary: "탁 트인 한강 뷰와 자전거 도로가 잘 갖춰져 있어 날씨 좋을 때 인기가 높습니다.",
    imageUrl: VS_IMAGES.yeouidoHangang,
    lat: 37.5284,
    lng: 126.9343,
  },
];



function badgeStyleByCongestion(level) {
  if (level === "혼잡") {
    return { backgroundColor: "#fee2e2", color: "#b91c1c", border: "1px solid #fca5a5" };
  }
  if (level === "보통") {
    return { backgroundColor: "#fef3c7", color: "#b45309", border: "1px solid #fcd34d" };
  }
  return { backgroundColor: "#dcfce7", color: "#15803d", border: "1px solid #86efac" };
}

function loadLeafletAssets() {
  return new Promise((resolve, reject) => {
    if (window.L) {
      resolve(window.L);
      return;
    }

    if (!document.getElementById("leaflet-css")) {
      const link = document.createElement("link");
      link.id = "leaflet-css";
      link.rel = "stylesheet";
      link.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
      document.head.appendChild(link);
    }

    const existingScript = document.getElementById("leaflet-js");
    if (existingScript) {
      existingScript.addEventListener("load", () => resolve(window.L));
      existingScript.addEventListener("error", reject);
      return;
    }

    const script = document.createElement("script");
    script.id = "leaflet-js";
    script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
    script.async = true;
    script.onload = () => resolve(window.L);
    script.onerror = reject;
    document.body.appendChild(script);
  });
}

function SeoulLeafletMap({ spots, activeSpotId, onSelectSpot }) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const layersRef = useRef([]);
  const [mapError, setMapError] = useState(false);

  useEffect(() => {
    let isMounted = true;

    loadLeafletAssets()
      .then((L) => {
        if (!isMounted || !mapContainerRef.current) return;

        if (!mapInstanceRef.current) {
          const map = L.map(mapContainerRef.current, {
            center: [37.561, 126.982],
            zoom: 12,
            zoomControl: true,
          });

          L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            attribution: "&copy; OpenStreetMap contributors",
            maxZoom: 18,
          }).addTo(map);

          mapInstanceRef.current = map;
        }

        const map = mapInstanceRef.current;
        layersRef.current.forEach((layer) => map.removeLayer(layer));
        layersRef.current = [];

        spots.forEach((spot) => {
          const isCrowded =
            spot.congestionLevel === "혼잡" || spot.populationIndex >= 75;
          const isSelected = spot.id === activeSpotId;

          if (isCrowded) {
            const redCircle = L.circle([spot.lat, spot.lng], {
              radius: 850,
              color: "#dc2626",
              weight: 2,
              fillColor: "#ef4444",
              fillOpacity: 0.25,
            }).addTo(map);
            layersRef.current.push(redCircle);
          }

          const markerColor = isCrowded
            ? "#dc2626"
            : spot.congestionLevel === "보통"
            ? "#d97706"
            : "#16a34a";

          const marker = L.circleMarker([spot.lat, spot.lng], {
            radius: isSelected ? 11 : 8,
            color: isSelected ? "#111827" : "#ffffff",
            weight: isSelected ? 3 : 2,
            fillColor: markerColor,
            fillOpacity: 0.95,
          })
            .addTo(map)
            .bindPopup(
              `<div style="font-size:13px;line-height:1.45;">
                <strong>${spot.name}</strong><br/>
                혼잡도: <b>${spot.congestionLevel}</b> (${spot.populationIndex})
              </div>`
            )
            .on("click", () => {
              onSelectSpot(spot.id);
            });

          if (isSelected) {
            marker.openPopup();
          }

          layersRef.current.push(marker);
        });

        setTimeout(() => {
          map.invalidateSize();
        }, 80);
      })
      .catch(() => {
        if (isMounted) setMapError(true);
      });

    return () => {
      isMounted = false;
    };
  }, [spots, activeSpotId, onSelectSpot]);

  useEffect(() => {
    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
    };
  }, []);

  if (mapError) {
    return (
      <div style={styles.mapFallbackBox}>
        Leaflet 지도를 불러오지 못했습니다. 네트워크 연결 또는 `leaflet` 패키지를 확인해주세요.
      </div>
    );
  }

  return <div ref={mapContainerRef} style={styles.leafletContainer} />;
}

const LEVELS = [
  { max: 30, label: "여유", color: "#2f9e6b" },
  { max: 55, label: "보통", color: "#c9a300" },
  { max: 75, label: "약간 붐빔", color: "#e8812f" },
  { max: 101, label: "붐빔", color: "#d4413a" },
];
const level = (v) => LEVELS.find((l) => v < l.max);

function Legend({ items }) {
  return (
    <div className="legend">
      {items.map((it) => (
        <span key={it.name}>
          <i style={{ background: it.color }} />
          {it.name}
        </span>
      ))}
    </div>
  );
}

/* ---------- 실시간 데이터 · 파이썬 그래프 연결 ---------- */
function useApi(url) {
  const [data, setData] = useState(null);
  useEffect(() => {
    if (!url) return undefined;
    let off = false;
    fetch(url).then((r) => r.json()).then((d) => { if (!off) setData(d); }).catch(() => {});
    return () => { off = true; };
  }, [url]);
  return data;
}

// 로딩/오류 상태까지 알려 주는 버전 (오류일 때만 샘플로 대체하는 화면용)
function useFetch(url) {
  const [st, setSt] = useState({ data: null, error: false });
  useEffect(() => {
    if (!url) return undefined;
    let off = false;
    setSt({ data: null, error: false });
    fetch(url).then((r) => (r.ok ? r.json() : Promise.reject(new Error("bad")))).then((d) => { if (!off) setSt({ data: d, error: false }); }).catch(() => { if (!off) setSt({ data: null, error: true }); });
    return () => { off = true; };
  }, [url]);
  return st;
}

const fmtPop = (n) => (n == null ? "집계 중" : n >= 10000 ? `${(n / 10000).toFixed(1)}만명` : `${Math.round(n).toLocaleString()}명`);
// API 한 건을 기존 카드가 쓰는 모양으로 바꿈
function toSpot(r) {
  return {
    id: r.area_cd,
    name: r.area_nm,
    district: r.gu || r.category,
    theme: r.category,
    congestionLevel: r.congest_lvl === "붐빔" ? "혼잡" : r.congest_lvl,
    rawLevel: r.congest_lvl,
    populationIndex: fmtPop(r.ppltn_mid),
    preferredAges: r.top_ages || [],
    weatherTag: r.temp != null ? `현재 기온 ${r.temp}℃` : "",
    commercialTag: "",
    articleTitle: "",
    article: r.article || null,
    summary: r.summary || `${r.category} · 지금 '${r.congest_lvl}' 단계 · 추정 인구 ${fmtPop(r.ppltn_mid)}`,
    imageUrl: r.image_url || undefined,
    lat: r.lat,
    lng: r.lng,
    ppltn: r.ppltn_mid || 0,
    ts: r.ts,
    metric: r.metric || "",
  };
}
// 관심 명소(API) 한 건을 카드가 쓰는 모양으로
function fromBookmark(b) {
  return toSpot({ ...b, summary: b.tip || "", temp: null });
}

const LVL_RANK = { 여유: 1, 보통: 2, "약간 붐빔": 3, 붐빔: 4 };
const shuffled = (arr, seed) => {
  const x = [...arr];
  let s = seed || 1;
  const rnd = () => { s = (s * 1664525 + 1013904223) % 4294967296; return s / 4294967296; };
  for (let i = x.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [x[i], x[j]] = [x[j], x[i]]; }
  return x;
};
const matchSpots = (list, q, n) => {
  const k = q.trim().toLowerCase();
  return list.filter((s) => `${s.name} ${s.district} ${s.theme}`.toLowerCase().includes(k)).slice(0, n);
};

// 팀 API 검색 결과(items)를 화면 데이터(spots)와 합침: API 결과를 먼저 두고, 자치구처럼 API가 못 찾는 검색은 화면 검색으로 보완
function mergeSearch(items, spots, q, n) {
  const byId = new Map(spots.map((s) => [s.id, s]));
  const api = (items || []).map((it) => byId.get(it.area_cd)).filter(Boolean);
  const seen = new Set(api.map((s) => s.id));
  const local = matchSpots(spots, q, n).filter((s) => !seen.has(s.id));
  return { list: [...api, ...local].slice(0, n), apiCount: Math.min(api.length, n) };
}
// 검색 결과 안내 문구 (예: " (Elasticsearch 3곳 · 자치구 등 화면 검색 2곳)")
const searchNote = (f, total) => {
  const eng = f.apiCount ? `${f.source === "elasticsearch" ? "Elasticsearch" : f.source || "검색 API"} ${f.apiCount}곳` : "";
  const rest = total - (f.apiCount || 0);
  const loc = rest > 0 ? `${f.apiCount ? "자치구 등 " : ""}화면 검색 ${rest}곳` : "";
  const t = [eng, loc].filter(Boolean).join(" · ");
  return t ? ` (${t})` : "";
};

// ---------- 팀 REST API (api.md) 도우미 ----------
const TOKEN_KEY = "city_token";
const getToken = () => { try { return localStorage.getItem(TOKEN_KEY) || ""; } catch { return ""; } };
const setToken = (t) => { try { if (t) localStorage.setItem(TOKEN_KEY, t); else localStorage.removeItem(TOKEN_KEY); } catch { /* 무시 */ } };
async function teamApi(path, { method = "GET", body } = {}) {
  const headers = {};
  const t = getToken();
  if (t) headers.Authorization = `Bearer ${t}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const r = await fetch(path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) {
    const detail = d && d.detail;
    const msg =
      (d && d.error) ||
      (typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((x) => `${(x.loc || []).slice(-1)[0] || "입력"}: ${x.msg}`).join(" / ") : "") ||
      "요청에 실패했습니다.";
    throw Object.assign(new Error(`${msg} (HTTP ${r.status})`), { code: r.status || 500 });
  }
  return d;
}
function sessionId() {
  try {
    let s = sessionStorage.getItem("city_sid");
    if (!s) { s = `sess_${Math.random().toString(36).slice(2, 10)}${Date.now().toString(36).slice(-4)}`; sessionStorage.setItem("city_sid", s); }
    return s;
  } catch { return "sess_anon"; }
}
// 사용자 행동 수집 (POST /api/events) — 팀 API 담당자 확인 전까지 꺼 둠. 허락을 받으면 true 로 바꾸세요.
const TRACK_EVENTS = false;
function track(event_type, extra = {}) {
  if (!TRACK_EVENTS) return;
  try {
    if (["view_area", "click_area", "route_request"].includes(event_type) && !String(extra.area_cd || "").startsWith("POI")) return;
    fetch("/api/events", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      keepalive: true,
      body: JSON.stringify({ session_id: sessionId(), event_type, device: window.innerWidth < 768 ? "mobile" : "desktop", ...extra }),
    }).catch(() => {});
  } catch { /* 무시 */ }
}

// 두 지점 사이 직선거리(km)// 두 지점 사이 직선거리(km)
function havKm(x, y) {
  const r = Math.PI / 180;
  const dp = (y.lat - x.lat) * r;
  const dl = (y.lng - x.lng) * r;
  const h = Math.sin(dp / 2) ** 2 + Math.cos(x.lat * r) * Math.cos(y.lat * r) * Math.sin(dl / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(h));
}

// 일정 간격(기본 60초)으로 다시 가져오는 버전 — 실시간 표시용
function usePoll(url, ms = 60000) {
  const [data, setData] = useState(null);
  useEffect(() => {
    let off = false;
    const load = () => fetch(url).then((r) => (r.ok ? r.json() : null)).then((d) => { if (!off) setData(d); }).catch(() => {});
    load();
    const t = setInterval(load, ms);
    return () => { off = true; clearInterval(t); };
  }, [url, ms]);
  return data;
}

const LVL_COLOR = { 여유: "#2f9e6b", 보통: "#c9a300", "약간 붐빔": "#e8812f", 붐빔: "#d4413a" };
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// 추천 동선 지도(마커·안내 표시)에 쓰는 스타일 (.an 안에서만 적용)
const MAP_CSS = `
.an{--ink:#1d2320;--muted:#6a706c;--line:#e4e1da;color:var(--ink);font-family:"Pretendard","Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",system-ui,sans-serif;line-height:1.55}
.an .levels i,.an .legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}
.an .legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--muted);margin-top:8px}
.an .sub{margin:18px 0 10px;font-weight:600;font-size:15px}
.an .kmap{width:100%;height:420px;border-radius:12px;border:1px solid var(--line)}
.an .kmk{position:relative;width:36px;height:36px;border-radius:50%;color:#fff;font-weight:700;font-size:13px;display:grid;place-items:center;border:2px solid #fff;box-shadow:0 1px 4px #0004;font-family:inherit}
.an .kmk.base{background:#1d2320;width:44px;height:44px}
.an .kmk b{position:absolute;top:-8px;right:-8px;width:18px;height:18px;border-radius:50%;background:#1d2320;font-size:11px;display:grid;place-items:center;border:1.5px solid #fff}
.an .kwrap{background:none;border:0}
.an .kmt{position:absolute;left:50%;top:100%;transform:translateX(-50%);margin-top:3px;font-size:12px;font-weight:600;color:#1d2320;background:#fffd;border-radius:6px;padding:1px 6px;white-space:nowrap;text-align:center;font-family:inherit}
`;

function CoinIcon({ size = 16 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" style={{ verticalAlign: "-3px" }}>
      <circle cx="12" cy="12" r="10" fill="#f59e0b" stroke="#b45309" strokeWidth="1.5" />
      <circle cx="12" cy="12" r="6.5" fill="none" stroke="#fde68a" strokeWidth="1.5" />
      <text x="12" y="16" textAnchor="middle" fontSize="10" fontWeight="700" fill="#92400e" fontFamily="sans-serif">₩</text>
    </svg>
  );
}

// 키워드·테마 하위 항목 옆의 대표 이미지 (API 이미지, 없으면 대체 이미지)
function SubThumb({ url, label, size = 26 }) {
  return (
    <SpotImage src={url || undefined} title={label} subtitle="" accent="#334155" style={{ width: size, height: size, borderRadius: "50%", objectFit: "cover", flex: "none" }} />
  );
}

// 추천 동선을 번호 순서대로 이어 보여 주는 지도
function CourseMap({ steps }) {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    const pts = (steps || []).filter((s) => typeof s.lat === "number" && typeof s.lng === "number");
    if (!el || pts.length === 0) return undefined;
    const map = L.map(el, { scrollWheelZoom: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap contributors" }).addTo(map);
    pts.forEach((s, i) => {
      const color = LVL_COLOR[s.level] || (s.level === "혼잡" ? LVL_COLOR["붐빔"] : "#6a706c");
      L.marker([s.lat, s.lng], {
        icon: L.divIcon({
          className: "kwrap",
          html: `<div class="kmk" style="background:${color}">${i + 1}</div><div class="kmt">${esc(s.name)}</div>`,
          iconSize: [36, 36],
          iconAnchor: [18, 18],
        }),
      }).addTo(map);
    });
    if (pts.length > 1) L.polyline(pts.map((s) => [s.lat, s.lng]), { color: "#173f35", weight: 4, opacity: 0.85, dashArray: "8 8" }).addTo(map);
    map.fitBounds(L.latLngBounds(pts.map((s) => [s.lat, s.lng])), { padding: [60, 60], maxZoom: 15 });
    const t = setTimeout(() => map.invalidateSize(), 0);
    return () => { clearTimeout(t); map.remove(); };
  }, [steps]);
  return <div ref={ref} className="kmap" />;
}

const PICK_PRESETS = [
  { id: "혼잡" },
  { id: "한산" },
  { id: "고궁", cat: "고궁·문화유산" },
  { id: "공원", cat: "공원" },
  { id: "관광", cat: "관광특구" },
  { id: "상권", cat: "발달상권" },
  { id: "번화가", cat: "인구밀집지역" },
  { id: "유행" },
];
const NEAR_KM = 5;

// 검색어 입력 0.3초 뒤 GET /api/search (Elasticsearch)를 부르고, 실패하거나 결과가 비면 화면 검색으로 보완
function useSearchSpots(query, spots, n) {
  const q = query.trim();
  const [res, setRes] = useState({ q: "", list: [], apiCount: 0, source: "" });
  useEffect(() => {
    if (!q) return undefined;
    let off = false;
    const timer = setTimeout(async () => {
      let items = [];
      let source = "";
      try {
        const d = await teamApi(`/api/search?q=${encodeURIComponent(q)}`);
        if (d && Array.isArray(d.items)) { items = d.items; source = d.source || ""; }
      } catch { /* 팀 API 실패 → 화면 검색만 사용 */ }
      const m = mergeSearch(items, spots, q, n);
      if (!off) setRes({ q, source, ...m });
    }, 300);
    return () => { off = true; clearTimeout(timer); };
  }, [q, spots, n]);
  if (!q) return { list: [], apiCount: 0, source: "", pending: false };
  return res.q === q ? { ...res, pending: false } : { list: matchSpots(spots, q, n), apiCount: 0, source: "", pending: true };
}

// 버튼별 8곳 추천. 테마·유행이 모자라면 나머지는 무작위로 채우고, 현재 위치가 있으면 반경 5km 안을 먼저
function pickPreset(all, p, seed, youngIds, near) {
  const byId = [...all].sort((x, y) => String(x.id).localeCompare(String(y.id)));
  const nearFirst = (list) => (near ? [...list.filter((s) => near.has(s.id)), ...list.filter((s) => !near.has(s.id))] : list);
  const level = (s) => LVL_RANK[s.rawLevel] || 0;
  let head = [];
  if (p.id === "혼잡") head = [...all].sort((x, y) => level(y) - level(x) || (y.ppltn || 0) - (x.ppltn || 0));
  else if (p.id === "한산") head = [...all].sort((x, y) => (level(x) || 9) - (level(y) || 9) || (x.ppltn || 0) - (y.ppltn || 0));
  else if (p.id === "유행") head = (youngIds || []).map((id) => all.find((s) => s.id === id)).filter(Boolean);
  else if (p.cat) head = shuffled(byId.filter((s) => s.theme === p.cat), seed);
  const used = new Set(head.map((s) => s.id));
  const rest = shuffled(byId.filter((s) => !used.has(s.id)), seed + 7);
  return [...nearFirst(head), ...nearFirst(rest)].slice(0, 8);
}

// 기준 명소에서 가까운 순서의 후보 (이미 고른 명소·자기 자신 제외)
const nearestPool = (all, base, n, excl) =>
  all
    .filter((s) => s.id !== base.id && !excl.has(s.id) && typeof s.lat === "number" && typeof s.lng === "number")
    .map((s) => ({ s, d: havKm(base, s) }))
    .sort((x, y) => x.d - y.d)
    .slice(0, n)
    .map((x) => x.s);
const lvlOf = (s) => LVL_RANK[s.rawLevel] || 0;
const isQuiet = (s) => lvlOf(s) >= 1 && lvlOf(s) <= 2; // 한산: 여유·보통 (팀 API의 quiet_only 기준)
const isBusy = (s) => lvlOf(s) >= 3; // 혼잡: 약간 붐빔·붐빔

// 1곳만 골랐을 때 더해 주는 명소 2곳 (가까운 10곳 안에서 고름, 같은 테마는 가장 가까운 2곳)
function addOnPicks(kind, all, base, selectedIds, youngRank) {
  const excl = new Set(selectedIds);
  let pool = nearestPool(all, base, 10, excl);
  if (kind === "quiet") pool = [...pool].sort((x, y) => lvlOf(x) - lvlOf(y) || (x.ppltn || 0) - (y.ppltn || 0));
  else if (kind === "busy") pool = [...pool].sort((x, y) => lvlOf(y) - lvlOf(x) || (y.ppltn || 0) - (x.ppltn || 0));
  else if (kind === "theme") pool = nearestPool(all.filter((s) => s.theme === base.theme), base, 2, excl);
  else if (kind === "young") pool = [...pool].sort((x, y) => (youngRank.get(x.id) ?? 9999) - (youngRank.get(y.id) ?? 9999));
  return pool.slice(0, 2);
}

// 4곳 이상 골랐을 때 일부 제외. 출발지는 절대 제외하지 않고, 다 빠지면 무작위 2곳을 남김
function applyExclusion(kind, chosen, startId, seed) {
  const start = chosen.find((s) => s.id === startId) || null;
  const others = chosen.filter((s) => !start || s.id !== start.id);
  let kept;
  if (kind === "noquiet") kept = others.filter((s) => !isQuiet(s));
  else if (kind === "nobusy") kept = others.filter((s) => !isBusy(s));
  else kept = start ? others.filter((s) => typeof s.lat === "number" && havKm(start, s) <= NEAR_KM) : others;
  if (kept.length === 0) kept = shuffled(others, seed).slice(0, 2);
  else if (!start && kept.length < 2) kept = [...kept, ...shuffled(others.filter((s) => !kept.includes(s)), seed).slice(0, 2 - kept.length)];
  const result = start ? [start, ...kept] : kept;
  return { spots: result, removed: chosen.filter((s) => !result.includes(s)) };
}

// 검색 + 버튼으로 명소를 고르는 화면 (나만의 동선, 추천에서 같이 사용)
function SpotPicker({ spots, selectedIds, onToggle, canSelect, onOpen, withNear = false, onSearch, withStart = false, startId = "", onSetStart }) {
  const [query, setQuery] = useState("");
  const [preset, setPreset] = useState(null);
  const [seed, setSeed] = useState(() => Math.floor(Math.random() * 1e9));
  const [anchorId, setAnchorId] = useState(""); // 마지막으로 고른 명소 (선택한 위치 근처의 기준)
  const [nearBase, setNearBase] = useState("");
  const [pickStart, setPickStart] = useState(false);
  const [hint, setHint] = useState("");
  const young = useApi(preset === "유행" ? "/city-api/explore?mode=keyword&sub=%EC%97%B0%EB%A0%B9&filter=AGE_YOUNG&limit=12" : "");
  const youngIds = young && Array.isArray(young.items) ? young.items.map((r) => r.area_cd) : [];
  const found = useSearchSpots(query, spots, 12);
  const anchor = spots.find((s) => s.id === anchorId) || null;
  const baseSpot = nearBase ? spots.find((s) => s.id === nearBase) || null : null;
  const startSpot = startId ? spots.find((s) => s.id === startId) || null : null;

  const { list, within } = useMemo(() => {
    if (query.trim()) return { list: found.list, within: 0 };
    if (baseSpot) {
      const dist = (s) => havKm(baseSpot, s);
      const inside = spots
        .filter((s) => s.id !== baseSpot.id && typeof s.lat === "number" && typeof s.lng === "number" && dist(s) <= NEAR_KM)
        .sort((x, y) => dist(x) - dist(y));
      const rest = shuffled(
        spots.filter((s) => s.id !== baseSpot.id && !inside.includes(s)).sort((x, y) => String(x.id).localeCompare(String(y.id))),
        seed + 3
      );
      return { list: [...inside, ...rest].slice(0, 8), within: Math.min(inside.length, 8) };
    }
    const p = PICK_PRESETS.find((x) => x.id === preset) || { id: "무작위" };
    return { list: pickPreset(spots, p, seed, youngIds, null), within: 0 };
  }, [spots, query, preset, seed, baseSpot, young, found]);

  const choosePreset = (id) => { setQuery(""); setNearBase(""); setPreset(id); setSeed(Math.floor(Math.random() * 1e9)); setHint(""); };
  const doNear = () => {
    if (!anchor) { setHint("명소를 하나 고른 뒤 눌러 주세요."); return; }
    setQuery(""); setPreset(null); setNearBase(anchor.id); setSeed(Math.floor(Math.random() * 1e9)); setHint("");
  };
  const onCard = (spot, isSelected) => {
    if (pickStart && onSetStart) { onSetStart(spot.id); setPickStart(false); setHint(""); return; }
    if (canSelect) {
      onToggle(spot.id);
      setAnchorId((prev) => (isSelected ? (prev === spot.id ? "" : prev) : spot.id));
    } else setAnchorId(spot.id);
  };
  const meta = { margin: "0 0 10px", fontSize: "13px", color: "#6b7280" };
  return (
    <div>
      <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center", margin: "0 0 10px" }}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onBlur={() => query.trim() && onSearch && onSearch(query.trim())}
          placeholder="명소·자치구 검색 (예: 경복궁, 종로구)"
          style={{ width: "100%", maxWidth: 360, padding: "9px 12px", border: "1px solid #cbd5e1", borderRadius: 8, font: "inherit" }}
        />
      </div>
      <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", margin: "0 0 10px" }}>
        {PICK_PRESETS.map((p) => (
          <button
            key={p.id}
            type="button"
            style={{ ...styles.filterChip, ...(!query.trim() && !baseSpot && preset === p.id ? styles.filterChipActive : {}) }}
            onClick={() => choosePreset(p.id)}
          >
            {p.id}
          </button>
        ))}
        {withStart && (
          <button
            type="button"
            style={{ ...styles.filterChip, ...(pickStart ? styles.filterChipActive : {}) }}
            onClick={() => { setPickStart((v) => !v); setHint(""); }}
          >
            출발할 명소
          </button>
        )}
        {withNear && (
          <button type="button" style={{ ...styles.filterChip, ...(baseSpot ? styles.filterChipActive : {}) }} onClick={doNear}>
            📍 선택한 위치 근처 ({NEAR_KM}km)
          </button>
        )}
      </div>
      {pickStart && <p style={{ ...meta, color: "#1d4ed8" }}>출발지로 정할 명소 카드를 눌러 주세요. 출발지는 동선에 반드시 포함되고 제외되지 않아요.</p>}
      {hint && <p style={{ ...meta, color: "#b91c1c" }}>{hint}</p>}
      {withStart && startSpot && (
        <p style={{ ...meta, color: "#1d4ed8" }}>
          출발할 명소: <strong>{startSpot.name}</strong>{" "}
          <button type="button" style={styles.smallActionBtn} onClick={() => onSetStart && onSetStart("")}>해제</button>
        </p>
      )}
      {withNear && anchor && (
        <p style={meta}>
          선택한 명소: <strong>{anchor.name}</strong>
          {!canSelect && onOpen && (
            <>
              {" "}
              <button type="button" style={styles.smallActionBtn} onClick={() => onOpen(anchor)}>지도에서 보기</button>
            </>
          )}
        </p>
      )}
      <p style={meta}>
        {query.trim()
          ? `검색 결과 ${list.length}곳${found.pending ? "" : searchNote(found, list.length)}`
          : baseSpot
            ? `${baseSpot.name} 반경 ${NEAR_KM}km 이내 ${within}곳${within < 8 ? " · 부족한 만큼 무작위 명소" : ""}`
            : preset
              ? `${preset} 추천 ${list.length}곳${preset !== "혼잡" && preset !== "한산" && preset !== "유행" ? " · 버튼을 다시 누르면 다른 명소" : ""}`
              : "무작위 8곳 · 버튼이나 검색으로 더 찾아보세요"}
      </p>
      <div style={styles.curationPickGrid}>
        {list.map((spot, idx) => {
          const isSelected = selectedIds.includes(spot.id);
          const lit = isSelected || (!canSelect && spot.id === anchorId);
          const dist = baseSpot && typeof spot.lat === "number" ? havKm(baseSpot, spot) : null;
          return (
            <button
              key={spot.id}
              type="button"
              onClick={() => onCard(spot, isSelected)}
              style={{ ...styles.curationPickCard, ...(lit ? styles.curationPickCardActive : {}) }}
            >
              <SpotImage src={spot.imageUrl} title={spot.name} subtitle={spot.district} accent="#1e3a8a" style={styles.miniThumb} />
              <div style={styles.spotTopRow}>
                <strong>{idx + 1}. {spot.name}</strong>
                <span style={styles.selectPill}>
                  {spot.id === startId ? "출발" : canSelect ? (isSelected ? "선택됨" : "선택") : spot.id === anchorId ? "선택됨" : "선택"}
                </span>
              </div>
              <div style={styles.spotMeta}>
                {spot.district} · {spot.theme} · {spot.congestionLevel}{dist != null ? ` · 기준에서 ${dist.toFixed(1)}km` : ""}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}

// 지도에서 고른 장소의 상세 (팀 API: 장소 상세 · 연관 기사 · 주변 관광지 카드)
function PlaceExtras({ spot }) {
  const real = String(spot.id).startsWith("POI");
  const detail = useApi(real ? `/api/places/${spot.id}` : "");
  const nearby = useApi(real && typeof spot.lat === "number" ? `/api/attractions/nearby?lat=${spot.lat}&lng=${spot.lng}&radius_m=1500&limit=4` : "");
  const arts = useApi(real ? `/api/places/${spot.id}/articles?limit=2` : "");
  useEffect(() => { if (real) track("view_area", { area_cd: spot.id, page: "/map" }); }, [spot.id, real]);
  if (!real) return null;
  const pop = detail && detail.population;
  const w = detail && detail.weather;
  const commerce = detail && Array.isArray(detail.commerce) ? detail.commerce : [];
  const items = nearby && Array.isArray(nearby.items) ? nearby.items : [];
  const articles = arts && Array.isArray(arts.articles) ? arts.articles : [];
  const line = { margin: "6px 0", fontSize: "13px", color: "#374151" };
  return (
    <div style={{ marginTop: "10px" }}>
      {pop && pop.congest_msg && <p style={line}>{pop.congest_msg}{pop.male_rate != null ? ` (남 ${pop.male_rate}% · 여 ${pop.female_rate}%)` : ""}</p>}
      {w && <p style={line}>🌤 {w.temp}℃ (체감 {w.sensible_temp}℃) · 강수 {w.precpt_type} · 미세먼지 {w.pm10_index}</p>}
      {commerce.length > 0 && <p style={line}>🛍 소비가 많은 업종: {commerce.slice(0, 3).map((c) => c.mid || c.lrg).join(", ")}</p>}
      {articles.map((x) => (
        <p key={x.kon_id} style={line}>
          📰 <a href={x.url} target="_blank" rel="noreferrer" style={{ color: "inherit" }}>{x.title}</a>
        </p>
      ))}
      {items.length > 0 && (
        <div style={{ marginTop: "8px" }}>
          <strong style={{ fontSize: "13px" }}>주변 관광지</strong>
          {items.map((it) => (
            <div key={it.kon_id} style={{ display: "flex", gap: "8px", margin: "8px 0" }}>
              <SpotImage src={it.image_url || undefined} title={it.title} subtitle={`${it.distance_m}m`} accent="#14532d" style={{ width: 64, height: 64, objectFit: "cover", borderRadius: 8, flex: "none" }} />
              <div style={{ fontSize: "12px", color: "#374151" }}>
                <strong>{it.title}</strong> · {it.distance_m}m
                <div>{[it.hours, it.fee].filter(Boolean).join(" · ")}</div>
                <div>{String(it.tour_overview || "").slice(0, 70)}{String(it.tour_overview || "").length > 70 ? "…" : ""}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [page, setPage] = useState("home");
  const [openMenu, setOpenMenu] = useState(null);
  const [categoryMode, setCategoryMode] = useState("keyword");
  const [selectedSubItem, setSelectedSubItem] = useState("혼잡도");
  const [selectedQuickFilter, setSelectedQuickFilter] = useState("ALL");

  // 우측 사이드 배너 펼침/접힘 상태
  const [sideBannerOpen, setSideBannerOpen] = useState(false);

  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [userProfile, setUserProfile] = useState({
    userId: "seoul_user",
    name: "서울탐험가",
    email: "explorer@seoul.kr",
    joinedAt: "2026-11-25",
  });

  const [authModal, setAuthModal] = useState(null);
  const [idInput, setIdInput] = useState("");
  const [nameInput, setNameInput] = useState("");
  const [emailInput, setEmailInput] = useState("");
  const [pwInput, setPwInput] = useState("");

  const [bookmarks, setBookmarks] = useState([]); // 서버(GET /api/users/bookmarks)에 저장된 내 관심 명소
  const [bmError, setBmError] = useState("");
  const selectedSpotIds = useMemo(() => bookmarks.map((b) => b.area_cd), [bookmarks]);
  const [tokens, setTokens] = useState(null); // 보유 토큰 (가입 선물 10개, 4곳 이상 경로 추천에 1개 사용)
  const [routeCount, setRouteCount] = useState(0); // 지금까지 받은 동선 추천 횟수(누적)
  const [routeBusy, setRouteBusy] = useState(false);
  const [routeResult, setRouteResult] = useState(() => {
    try { return JSON.parse(localStorage.getItem("city_last_route") || "null"); } catch { return null; }
  });
  const [startId, setStartId] = useState(() => {
    try { return localStorage.getItem("city_start") || ""; } catch { return ""; }
  });
  const [routeMenu, setRouteMenu] = useState(null); // "single"(1곳 선택) | "many"(4곳 이상) | null
  const [routeShown, setRouteShown] = useState(false); // '동선 추천받기'를 누르기 전에는 지도·결과를 숨김
  const [showTransit, setShowTransit] = useState(false);
  const [activeMapSpotId, setActiveMapSpotId] = useState("hongdae");

  // ===== 데이터 출처: 팀 REST API(api.md) 우선, 실패하면 우리 파이썬 서버(/city-api) =====
  const mainFeed = useApi("/api/portal/main-feed");
  const commCats = useApi("/city-api/commerce_categories?limit=12");
  const commChips = Array.isArray(commCats) ? commCats.map((c) => ({ id: c.id, label: c.name })) : [];
  const eventsApi = useApi("/city-api/events?limit=4");
  const homeArtApi = useApi("/city-api/articles?limit=3");
  const teamLive = usePoll("/api/places/live", 60000);
  const allApi = usePoll("/city-api/explore?filter=ALL&limit=200", 60000);
  const teamItems = Array.isArray(teamLive?.items) ? teamLive.items : [];
  const liveItems = teamItems.length ? teamItems : Array.isArray(allApi?.items) ? allApi.items : [];
  const liveLabel = teamItems.length ? "API 실시간" : liveItems.length ? (allApi?.source === "redis" ? "Redis 실시간" : "DB 최신값") : "";
  const liveTs = liveItems.length ? String(liveItems[0].ts || "").slice(11, 16) : "";
  const imgByCd = useMemo(() => Object.fromEntries(liveItems.filter((x) => x.image_url).map((x) => [x.area_cd, x.image_url])), [liveItems]);
  const guByCd = useMemo(() => Object.fromEntries(liveItems.filter((x) => x.gu).map((x) => [x.area_cd, x.gu])), [liveItems]);

  const liveInfo = liveItems.length ? { label: liveLabel, ts: liveTs } : null;
  const top5CongestedSpots = useMemo(() => {
    if (liveItems.length) {
      return [...liveItems]
        .sort((x, y) => (LVL_RANK[y.congest_lvl] || 0) - (LVL_RANK[x.congest_lvl] || 0) || (y.ppltn_mid || 0) - (x.ppltn_mid || 0))
        .slice(0, 5)
        .map((r) => ({
          id: r.area_cd,
          name: r.area_nm,
          district: r.gu || r.category,
          congestionLevel: r.congest_lvl === "붐빔" ? "혼잡" : r.congest_lvl,
          populationIndex: r.congest_lvl,
        }));
    }
    return [...ATTRACTIONS].sort((x, y) => y.populationIndex - x.populationIndex).slice(0, 5);
  }, [liveItems]);

  const homeEvents = useMemo(() => {
    const t = mainFeed?.upcoming_events;
    if (Array.isArray(t) && t.length) {
      return t.slice(0, 4).map((e) => ({
        id: e.event_id,
        category: "행사·축제",
        title: e.title,
        period: `${String(e.start_date || "").replace(/-/g, ".")} ~ ${String(e.end_date || "").replace(/-/g, ".")}`,
        place: e.place || "",
        imageUrl: e.image_url || undefined,
        url: e.url || "https://korean.visitseoul.net/events/",
      }));
    }
    if (Array.isArray(eventsApi) && eventsApi.length) {
      return eventsApi.map((e) => ({
        id: e.event_id,
        category: "행사",
        title: e.name,
        period: String(e.period || "").replace(/-/g, ".").replace("~", " ~ "),
        place: [e.place, e.area_nm].filter(Boolean).join(" · "),
        imageUrl: undefined,
        url: e.url,
      }));
    }
    return VISITSEOUL_UPCOMING;
  }, [mainFeed, eventsApi]);
  const homeArticles = useMemo(() => {
    const t = mainFeed?.articles;
    if (Array.isArray(t) && t.length) {
      return t.slice(0, 3).map((x) => ({ id: x.kon_id, badge: x.published, title: x.title, summary: "비짓서울 기사", imageUrl: x.image_url || undefined, url: x.url }));
    }
    if (Array.isArray(homeArtApi) && homeArtApi.length) {
      return homeArtApi.map((x) => ({
        id: x.kon_id,
        badge: x.published,
        title: x.title,
        summary: x.places && x.places.length ? `언급 명소: ${x.places.join(", ")}` : "비짓서울 기사",
        imageUrl: undefined,
        url: x.url,
      }));
    }
    return VISITSEOUL_ARTICLES;
  }, [mainFeed, homeArtApi]);
  const homeTravel = useMemo(() => {
    const f = mainFeed?.featured_attractions;
    return Array.isArray(f) && f.length
      ? f.slice(0, 3).map((x) => ({ id: x.kon_id, tag: "추천 명소", title: x.title, summary: x.address || "", imageUrl: x.image_url || undefined, relatedSpotId: null, url: "https://korean.visitseoul.net/" }))
      : VISITSEOUL_TRAVEL_INFO;
  }, [mainFeed]);
  const repImages = useMemo(() => {
    const withImg = liveItems.filter((x) => x.image_url);
    const topBy = (pred) => ([...withImg].filter(pred).sort((x, y) => (y.ppltn_mid || 0) - (x.ppltn_mid || 0))[0] || {}).image_url;
    const feed = mainFeed || {};
    return {
      혼잡도: topBy((x) => (LVL_RANK[x.congest_lvl] || 0) >= 3),
      연령: topBy((x) => x.category === "관광특구"),
      날씨: topBy((x) => x.category === "공원"),
      기사: (feed.articles && feed.articles[0] && feed.articles[0].image_url) || (feed.featured_attractions && feed.featured_attractions[0] && feed.featured_attractions[0].image_url),
      상권: topBy((x) => x.category === "발달상권"),
      전체보기: topBy(() => true),
      "고궁·문화유산": topBy((x) => x.category === "고궁·문화유산"),
      공원: topBy((x) => x.category === "공원"),
      관광특구: topBy((x) => x.category === "관광특구"),
      발달상권: topBy((x) => x.category === "발달상권"),
      인구밀집지역: topBy((x) => x.category === "인구밀집지역"),
    };
  }, [liveItems, mainFeed]);
  const heroImg = (liveItems.find((x) => x.area_nm === "경복궁") || {}).image_url || VS_IMAGES.gyeongbokgungHero;

  const sampleFiltered = useMemo(() => {
    return ATTRACTIONS.filter((spot) => {
      const matchesCategory =
        categoryMode === "keyword"
          ? !selectedSubItem || spot.keywords.includes(selectedSubItem)
          : true;

      if (!matchesCategory) return false;

      switch (selectedQuickFilter) {
        case "CONGESTION_HIGH":
          return spot.congestionLevel === "혼잡" || spot.populationIndex >= 75;
        case "CONGESTION_LOW":
          return spot.congestionLevel === "여유" || spot.populationIndex < 45;
        case "AGE_10":
          return spot.preferredAges.includes("10대");
        case "AGE_20":
          return spot.preferredAges.includes("20대");
        case "AGE_30":
          return spot.preferredAges.includes("30대");
        case "WEATHER_GOOD":
          return spot.keywords.includes("날씨") || spot.theme === "공원";
        case "MARKET_HOT":
          return spot.keywords.includes("상권") || spot.theme.includes("상권");
        default:
          return true;
      }
    });
  }, [categoryMode, selectedSubItem, selectedQuickFilter]);

  const [themeSort, setThemeSort] = useState("혼잡도 높은 순");
  const [themePage, setThemePage] = useState(1);
  useEffect(() => { setThemePage(1); }, [categoryMode, selectedSubItem, themeSort]);
  useEffect(() => {
    if (categoryMode === "theme" && !themeSortOptions(selectedSubItem).some((o) => o.id === themeSort)) setThemeSort("혼잡도 높은 순");
  }, [categoryMode, selectedSubItem]);
  useEffect(() => {
    if (categoryMode === "keyword" && selectedSubItem === "상권" && selectedQuickFilter === "ALL" && commChips.length) setSelectedQuickFilter(commChips[0].id);
  }, [categoryMode, selectedSubItem, selectedQuickFilter, commChips.length]);
  const exploreChips = categoryMode === "keyword" ? keywordChips(selectedSubItem, commChips) : themeSortOptions(selectedSubItem);
  const exploreUrl =
    categoryMode === "theme"
      ? `/city-api/explore?mode=theme&sub=${encodeURIComponent(themeSort)}&category=${encodeURIComponent(selectedSubItem || "전체보기")}&limit=200`
      : `/city-api/explore?mode=keyword&sub=${encodeURIComponent(selectedSubItem || "")}&filter=${encodeURIComponent(selectedQuickFilter)}&limit=30`;
  const explore = useFetch(exploreUrl);
  const exploreSpots = useMemo(
    () => (explore.data?.items ? explore.data.items.map((r) => toSpot({ ...r, image_url: imgByCd[r.area_cd], gu: guByCd[r.area_cd] })) : null),
    [explore.data, imgByCd, guByCd]
  );
  const filteredAttractions = exploreSpots ?? (explore.error ? sampleFiltered : []);
  const visibleSpots = categoryMode === "theme" ? filteredAttractions.slice((themePage - 1) * 10, themePage * 10) : filteredAttractions;
  const exploreLabel = explore.error
    ? "예시 데이터 (서버에 연결되지 않음)"
    : explore.data
      ? `${explore.data.source === "redis" ? "Redis 실시간" : "DB 최신값"} · ${String((explore.data.items[0] || {}).ts || "").slice(11, 16)} 기준`.replace(" · 기준", "")
      : "불러오는 중…";

  // 전체 121곳 (나만의 동선·마이페이지용)
  const spotsAll = useMemo(() => (liveItems.length ? liveItems.map(toSpot) : ATTRACTIONS), [liveItems]);
  const [myQuery, setMyQuery] = useState("");
  const mySearch = useSearchSpots(myQuery, spotsAll, 8);
  const mySearchResults = mySearch.list;

  const userSelectedSpots = useMemo(
    () => bookmarks.map((b) => spotsAll.find((s) => s.id === b.area_cd) || fromBookmark(b)),
    [bookmarks, spotsAll]
  );

  const FREE_STOPS = 3; // 3곳 이하 동선 추천은 누적 20회까지 무료
  const FREE_ROUTES = 20;
  const routeOwned = Boolean(routeResult) && routeResult.uid === userProfile.userId;
  const routeSpots = useMemo(
    () =>
      routeOwned
        ? routeResult.codes
            .map((c) => {
              const bm = bookmarks.find((b) => b.area_cd === c);
              return spotsAll.find((s) => s.id === c) || (bm ? fromBookmark(bm) : null);
            })
            .filter(Boolean)
        : [],
    [routeOwned, routeResult, spotsAll, bookmarks]
  );
  // 팀 API 결과가 없을 때의 대체 계산: 가까운 순서로 이어 붙임 (직선거리)
  const routeStart = routeOwned ? routeResult.start || "" : "";
  const routePlan = useMemo(() => {
    if (routeSpots.length < 2) return { ordered: [], totalKm: 0 };
    const ok = routeSpots.every((s) => typeof s.lat === "number" && typeof s.lng === "number");
    let ordered;
    if (!ok) {
      ordered = routeSpots.map((s) => ({ ...s, legKm: 0 }));
    } else {
      const pool = [...routeSpots];
      const si = routeStart ? pool.findIndex((s) => s.id === routeStart) : -1;
      let cur = si >= 0 ? pool.splice(si, 1)[0] : pool.shift();
      ordered = [{ ...cur, legKm: 0 }];
      while (pool.length) {
        let bi = 0;
        let bd = Infinity;
        pool.forEach((s, k) => { const d = havKm(cur, s); if (d < bd) { bd = d; bi = k; } });
        const nx = pool.splice(bi, 1)[0];
        ordered.push({ ...nx, legKm: bd });
        cur = nx;
      }
    }
    return { ordered, totalKm: ordered.reduce((t, s) => t + s.legKm, 0) };
  }, [routeSpots, routeStart]);
  const routeApi = routeOwned ? routeResult.api : null;
  const routeSteps = useMemo(() => {
    if (Array.isArray(routeApi?.course) && routeApi.course.length) {
      return routeApi.course.map((c) => ({
        id: c.area_cd,
        name: c.area_nm,
        label: c.course_label,
        level: c.congest_lvl,
        lat: c.lat,
        lng: c.lng,
        note: [c.weather, c.tip].filter(Boolean).join(" · "),
        move: c.step > 1 ? `이전 코스에서 ${c.dist_from_prev_km}km · 약 ${c.travel_minutes}분 이동` : "",
      }));
    }
    return routePlan.ordered.map((s, i) => ({
      id: s.id,
      name: s.name,
      label: i === 0 && routeStart ? "출발" : `${i + 1}코스`,
      level: s.congestionLevel,
      lat: s.lat,
      lng: s.lng,
      note: s.weatherTag || "",
      move: i > 0 ? `이전 코스에서 직선 약 ${s.legKm.toFixed(1)}km` : "",
    }));
  }, [routeApi, routePlan, routeStart]);
  const routeSummary = routeApi?.summary_text || (routeSpots.length ? `총 ${routeSpots.length}개 명소 연결 · 직선 이동거리 합계 약 ${routePlan.totalKm.toFixed(1)}km (${routeStart ? "출발지에서 가까운 순서" : "가까운 순서"})` : "");
  const needToken = selectedSpotIds.length > FREE_STOPS || routeCount >= FREE_ROUTES;
  const sameSelection = routeOwned && (routeResult.selection || routeResult.codes).join(",") === selectedSpotIds.join(",");
  const startSpotId = selectedSpotIds.includes(startId) ? startId : "";
  const startSpotObj = userSelectedSpots.find((s) => s.id === startSpotId) || null;
  useEffect(() => { if (page !== "curation") { setRouteShown(false); setRouteMenu(null); } }, [page]);
  const youngAll = useApi(page === "curation" ? "/city-api/explore?mode=keyword&sub=%EC%97%B0%EB%A0%B9&filter=AGE_YOUNG&limit=200" : "");
  const youngRank = useMemo(() => new Map((youngAll && Array.isArray(youngAll.items) ? youngAll.items : []).map((r, i) => [r.area_cd, i])), [youngAll]);
  const transitIds = routeShown && showTransit && routeSteps.length ? routeSteps.map((s) => s.id).join(",") : "";
  const transitInfo = useApi(transitIds ? `/city-api/transit_info?codes=${transitIds}` : "");
  // 이동 수단 비교(추정): 주변 역·정류장이 있는지와 직선거리로 계산한 값이며 실제 길찾기 결과가 아님
  const transitText = (prev, cur) => {
    const ti = transitInfo && !transitInfo.detail ? transitInfo : null;
    if (!ti || typeof prev.lat !== "number" || typeof cur.lat !== "number") return "";
    const d = havKm(prev, cur) * 1.3;
    const a1 = ti[prev.id];
    const b1 = ti[cur.id];
    const sub = a1 && b1 && a1.subway > 0 && b1.subway > 0 ? Math.round(10 + (d / 32) * 60) : null;
    const bus = a1 && b1 && a1.bus > 0 && b1.bus > 0 ? Math.round(8 + (d / 17) * 60) : null;
    if (sub == null && bus == null) return "지하철·버스 정보를 찾지 못했습니다";
    if (sub != null && bus != null) return `지하철 약 ${sub}분 · 버스 약 ${bus}분 → ${sub <= bus ? `지하철이 약 ${bus - sub}분 빠를 것으로 추정` : `버스가 약 ${sub - bus}분 빠를 것으로 추정`}`;
    return sub != null ? `지하철 약 ${sub}분 (버스 정보 없음)` : `버스 약 ${bus}분 (지하철 정보 없음)`;
  };

  const handleSelectSubItem = (mode, subItem) => {
    setCategoryMode(mode);
    setSelectedSubItem(subItem);
    setSelectedQuickFilter(mode === "keyword" ? defaultFilterFor(subItem) : "ALL");
    setOpenMenu(null);
    setPage("explore");
  };

  const [authError, setAuthError] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  const [ageInput, setAgeInput] = useState("20");
  useEffect(() => { setAuthError(""); }, [authModal]);

  const applyUser = (u) => {
    setUserProfile({ userId: u.user_id, loginId: u.login_id, name: u.nickname, email: u.email, joinedAt: u.created_at, ageGroup: u.age_group });
    setIsLoggedIn(true);
  };

  // 새로고침해도 로그인 유지: 저장된 토큰으로 내 정보를 다시 조회
  useEffect(() => {
    if (!getToken()) return;
    teamApi("/api/auth/me").then((d) => applyUser(d.user)).catch(() => setToken(""));
  }, []);

  const loadBookmarks = async () => {
    try {
      const d = await teamApi("/api/users/bookmarks");
      setBookmarks(d.bookmarks || []);
      setBmError("");
    } catch (e) {
      setBmError(e.message || "관심 명소를 불러오지 못했습니다.");
    }
  };
  useEffect(() => { if (isLoggedIn) loadBookmarks(); else setBookmarks([]); }, [isLoggedIn]);

  const loadTokens = async () => {
    try {
      const d = await teamApi("/city-api/tokens");
      setTokens(d.balance);
      setRouteCount(d.route_count || 0);
    } catch {
      setTokens(null);
    }
  };
  useEffect(() => { if (isLoggedIn) loadTokens(); else setTokens(null); }, [isLoggedIn]);

  // 동선 추천 1회 실행. 4곳 이상(고른 개수 기준)이거나 누적 20회를 넘으면 토큰 1개 (서버에서 횟수·토큰을 함께 처리)
  const runRoute = async ({ spotsToUse, selection, selectionSize, startCode, note }) => {
    if (routeBusy || spotsToUse.length < 2) return;
    setRouteBusy(true);
    try {
      const u = await teamApi("/city-api/route_usage", { method: "POST", body: { spots: selectionSize } });
      setTokens(u.balance);
      setRouteCount(u.route_count);
      const codes = spotsToUse.map((s) => s.id);
      let api = null;
      if (!startCode) {
        try { api = await teamApi("/api/route-recommend", { method: "POST", body: { area_codes: codes } }); } catch { api = null; }
      }
      const rec = { uid: userProfile.userId, codes, selection, start: startCode || "", note: note || "", api, at: Date.now() };
      setRouteResult(rec);
      try { localStorage.setItem("city_last_route", JSON.stringify(rec)); } catch { /* 무시 */ }
      setRouteShown(true);
      setRouteMenu(null);
      track("route_request", { area_cd: codes[0], page: "/curation" });
      setBmError("");
    } catch (e) {
      setBmError(e.message || "동선 추천을 받지 못했습니다.");
    } finally {
      setRouteBusy(false);
    }
  };

  // '동선 추천받기' 버튼: 1곳이면 함께 갈 명소 고르기, 4곳 이상이면 제외 옵션, 2~3곳이면 바로 추천
  const handleRecommendClick = () => {
    const n = selectedSpotIds.length;
    if (n === 0 || routeBusy) return;
    if (n === 1) { setRouteMenu("single"); return; }
    if (n >= 4) { setRouteMenu("many"); return; }
    runRoute({ spotsToUse: userSelectedSpots, selection: selectedSpotIds, selectionSize: n, startCode: startSpotId });
  };

  const ADDON_LABEL = { quiet: "근처 한산한 명소", busy: "근처 혼잡한 명소", theme: "같은 테마 명소", young: "유행하는 명소" };
  const handleAddOn = async (kind) => {
    const base = userSelectedSpots[0];
    if (!base || routeBusy) return;
    const picks = addOnPicks(kind, spotsAll, base, selectedSpotIds, youngRank);
    if (!picks.length) { setBmError("조건에 맞는 근처 명소를 찾지 못했습니다."); return; }
    let list = bookmarks;
    for (const s of picks) {
      try {
        const d = await teamApi("/api/users/bookmarks/toggle", { method: "POST", body: { area_cd: s.id } });
        list = d.bookmarks || list;
      } catch (e) { setBmError(e.message || "명소를 추가하지 못했습니다."); return; }
    }
    setBookmarks(list);
    const now = [base, ...picks];
    await runRoute({ spotsToUse: now, selection: now.map((s) => s.id), selectionSize: now.length, startCode: base.id, note: `${ADDON_LABEL[kind]} 추가: ${picks.map((s) => s.name).join(", ")}` });
  };

  const EXCL_LABEL = { noquiet: "한산한 명소", nobusy: "혼잡한 명소", near: "출발지에서 5km를 넘는 명소" };
  const handleExclude = (kind) => {
    const { spots, removed } = applyExclusion(kind, userSelectedSpots, startSpotId, Math.floor(Math.random() * 1e9));
    runRoute({
      spotsToUse: spots,
      selection: selectedSpotIds,
      selectionSize: selectedSpotIds.length,
      startCode: startSpotId,
      note: removed.length ? `${EXCL_LABEL[kind]} 제외: ${removed.map((s) => s.name).join(", ")}` : `${EXCL_LABEL[kind]}가 없어 제외한 명소가 없어요`,
    });
  };

  // 출발할 명소 지정/해제 (지정하면 선택 목록에도 들어가고, 동선에 반드시 포함됨)
  const handleSetStart = async (id) => {
    setStartId(id);
    try { if (id) localStorage.setItem("city_start", id); else localStorage.removeItem("city_start"); } catch { /* 무시 */ }
    if (id && !selectedSpotIds.includes(id)) await handleToggleSpot(id);
  };

  // 관심 명소 추가/해제 (POST /api/users/bookmarks/toggle) — 서버에 저장되므로 새로고침해도 유지
  const handleToggleSpot = async (id) => {
    if (!isLoggedIn) { setAuthModal("login"); return; }
    try {
      const d = await teamApi("/api/users/bookmarks/toggle", { method: "POST", body: { area_cd: id } });
      setBookmarks(d.bookmarks || []);
      setBmError("");
      if (d.action === "added") track("click_recommend", { area_cd: id, page: "/mypage" });
    } catch (e) {
      setBmError(e.message || "관심 명소를 바꾸지 못했습니다.");
    }
  };

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    setAuthBusy(true);
    try {
      const isSignup = authModal === "signup";
      const body = isSignup
        ? { email: emailInput.trim(), password: pwInput, nickname: nameInput.trim(), age_group: ageInput }
        : { email: emailInput.trim(), password: pwInput };
      const d = await teamApi(`/api/auth/${isSignup ? "signup" : "login"}`, { method: "POST", body });
      if (!d.access_token || !d.user) {
        throw Object.assign(new Error("서버 응답에 로그인 정보(access_token, user)가 없습니다. 명세와 응답이 다른지 확인해 주세요."), { code: 502 });
      }
      setToken(d.access_token);
      applyUser(d.user);
      if (isSignup) setPage("mypage");
      setAuthModal(null);
      setNameInput("");
      setEmailInput("");
      setPwInput("");
    } catch (err) {
      setAuthError(err.code ? err.message : "서버에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.");
    } finally {
      setAuthBusy(false);
    }
  };

  const handleLogout = () => {
    setToken("");
    setBookmarks([]);
    setIsLoggedIn(false);
    if (page === "curation" || page === "mypage") {
      setPage("home");
    }
  };

  const mapSpots = useMemo(() => {
    const pts = liveItems.filter((r) => typeof r.lat === "number" && typeof r.lng === "number");
    if (!pts.length) return ATTRACTIONS;
    const V = { 여유: 20, 보통: 45, "약간 붐빔": 65, 붐빔: 90 };
    return [...pts]
      .sort((x, y) => (y.ppltn_mid || 0) - (x.ppltn_mid || 0))
      .map((r) => ({ ...toSpot({ ...r, gu: r.gu || guByCd[r.area_cd] }), populationIndex: V[r.congest_lvl] ?? 45, popText: fmtPop(r.ppltn_mid) }));
  }, [liveItems, guByCd]);
  const activeMapSpot = mapSpots.find((s) => s.id === activeMapSpotId) || mapSpots[0];

  return (
    <div style={styles.pageWrapper} onClick={() => openMenu && setOpenMenu(null)}>
      <header style={styles.header} onClick={(e) => e.stopPropagation()}>
        <div style={styles.headerInner}>
          <button
            type="button"
            style={styles.brandBtn}
            onClick={() => {
              setPage("home");
              setOpenMenu(null);
            }}
          >
            지금 가도 돼?
          </button>

          <nav style={styles.navGroup}>
            <div style={styles.dropdownWrap}>
              <button
                type="button"
                style={{
                  ...styles.navBtn,
                  ...(page === "explore" && categoryMode === "keyword"
                    ? styles.navBtnActive
                    : {}),
                }}
                onClick={() =>
                  setOpenMenu((prev) => (prev === "keyword" ? null : "keyword"))
                }
              >
                키워드별 소개 ▾
              </button>

              {openMenu === "keyword" && (
                <div style={styles.dropdownMenu}>
                  {KEYWORD_SUBITEMS.map((item) => (
                    <button
                      key={item}
                      type="button"
                      style={{ ...styles.dropdownItem, display: "flex", alignItems: "center", gap: "8px" }}
                      onClick={() => handleSelectSubItem("keyword", item)}
                    >
                      <SubThumb url={repImages[item]} label={item} />
                      {item}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div style={styles.dropdownWrap}>
              <button
                type="button"
                style={{
                  ...styles.navBtn,
                  ...(page === "explore" && categoryMode === "theme"
                    ? styles.navBtnActive
                    : {}),
                }}
                onClick={() =>
                  setOpenMenu((prev) => (prev === "theme" ? null : "theme"))
                }
              >
                테마별 소개 ▾
              </button>

              {openMenu === "theme" && (
                <div style={styles.dropdownMenu}>
                  {THEME_SUBITEMS.map((item) => (
                    <button
                      key={item}
                      type="button"
                      style={{ ...styles.dropdownItem, display: "flex", alignItems: "center", gap: "8px" }}
                      onClick={() => handleSelectSubItem("theme", item)}
                    >
                      <SubThumb url={repImages[item]} label={item} />
                      {item}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <button
              type="button"
              style={{
                ...styles.navBtn,
                ...(page === "map" ? styles.navBtnActive : {}),
              }}
              onClick={() => {
                setOpenMenu(null);
                setPage("map");
              }}
            >
              지도로 보기
            </button>
            <button
              type="button"
              style={{
                ...styles.navBtn,
                ...(page === "recommend" ? styles.navBtnActive : {}),
              }}
              onClick={() => {
                setOpenMenu(null);
                setPage("recommend");
              }}
            >
              추천
            </button>

            {isLoggedIn && (
              <>
                <button
                  type="button"
                  style={{
                    ...styles.navBtn,
                    ...(page === "mypage" || page === "curation" ? styles.navBtnActive : {}),
                  }}
                  onClick={() => {
                    setOpenMenu(null);
                    setPage("mypage");
                  }}
                >
                  마이페이지
                </button>
              </>
            )}
          </nav>

          <div style={styles.authGroup}>
            {isLoggedIn ? (
              <>
                <button
                  type="button"
                  style={styles.userChipBtn}
                  onClick={() => setPage("mypage")}
                >
                  {userProfile.name}님 <CoinIcon /> {tokens ?? "-"}
                </button>
                <button
                  type="button"
                  style={styles.outlineAuthBtn}
                  onClick={handleLogout}
                >
                  로그아웃
                </button>
              </>
            ) : (
              <button
                type="button"
                style={styles.outlineAuthBtn}
                onClick={() => setAuthModal("login")}
              >
                로그인
              </button>
            )}
            <button
              type="button"
              style={styles.solidAuthBtn}
              onClick={() => setAuthModal("signup")}
            >
              회원가입
            </button>
          </div>
        </div>
      </header>

      {/* VisitSeoul 스타일 우측 사이드 배너 (접힘/펼침 -> 실시간 혼잡도 TOP 5) */}
      <aside
        style={{
          ...styles.sideBannerWrap,
          transform: sideBannerOpen ? "translateX(0)" : "translateX(280px)",
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          style={styles.sideBannerTab}
          onClick={() => setSideBannerOpen((prev) => !prev)}
          aria-expanded={sideBannerOpen}
        >
          <span style={styles.sideBannerTabDot} />
          <span>혼잡 TOP 5</span>
          <span style={{ fontSize: "11px" }}>{sideBannerOpen ? "❯" : "❮"}</span>
        </button>

        <div style={styles.sideBannerPanel}>
          <div style={styles.sideBannerHeader}>
            <div>
              <div style={styles.sideBannerTitle}>실시간 혼잡 TOP 5</div>
              <div style={styles.sideBannerSub}>
                {liveInfo
                  ? `${liveInfo.label} · ${liveInfo.ts} 기준 · 1분마다 갱신`
                  : "예시 데이터 (서버에 연결되지 않음)"}
              </div>
            </div>
            <button
              type="button"
              style={styles.sideCloseBtn}
              onClick={() => setSideBannerOpen(false)}
            >
              ✕
            </button>
          </div>

          <ol style={styles.top5List}>
            {top5CongestedSpots.map((spot, idx) => (
              <li key={spot.id}>
                <button
                  type="button"
                  style={styles.top5ItemBtn}
                  onClick={() => {
                    setActiveMapSpotId(spot.id);
                    setPage("map");
                    setSideBannerOpen(false);
                  }}
                >
                  <span style={styles.top5Rank}>{idx + 1}</span>
                  <div style={styles.top5Info}>
                    <strong style={styles.top5Name}>{spot.name}</strong>
                    <span style={styles.top5District}>{spot.district}</span>
                  </div>
                  <span
                    style={{
                      ...styles.levelBadge,
                      ...badgeStyleByCongestion(spot.congestionLevel),
                    }}
                  >
                    {spot.populationIndex}
                  </span>
                </button>
              </li>
            ))}
          </ol>

          <button
            type="button"
            style={styles.sideMapLinkBtn}
            onClick={() => {
              setPage("map");
              setSideBannerOpen(false);
            }}
          >
            지도에서 빨간색 혼잡 구역 전체 보기 →
          </button>
        </div>
      </aside>

      {/* 1. 메인 페이지 */}
      {page === "home" && (
        <div>
          <section style={styles.topHalfHero}>
            <SpotImage
              src={heroImg}
              title="경복궁 · 지금 가도 돼?"
              subtitle="서울 실시간 명소 & 혼잡도 안내"
              accent="#1e293b"
              style={styles.topHalfHeroImg}
            />
          </section>

          <section style={styles.bottomHalfSection}>
            <div style={styles.bottomHalfInner}>
              <div style={styles.vsBlock}>
                <div style={styles.vsBlockHeader}>
                  <h2 style={styles.vsBlockTitle}>서울 UPCOMING</h2>
                  <a
                    href="https://korean.visitseoul.net/events/"
                    target="_blank"
                    rel="noreferrer"
                    style={styles.vsMoreLink}
                  >
                    VisitSeoul 행사 전체보기 ↗
                  </a>
                </div>
                <div style={styles.vsGrid4}>
                  {homeEvents.map((item) => (
                    <a
                      key={item.id}
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      style={styles.vsCardLink}
                    >
                      <SpotImage
                        src={item.imageUrl}
                        title={item.title}
                        subtitle={item.place}
                        accent="#1e3a8a"
                        style={styles.cardThumb}
                      />
                      <span style={styles.vsCategoryPill}>{item.category}</span>
                      <strong style={styles.vsCardTitle}>{item.title}</strong>
                      <p style={styles.vsCardMeta}>📅 {item.period}</p>
                      <p style={styles.vsCardMeta}>📍 {item.place}</p>
                    </a>
                  ))}
                </div>
              </div>

              <div style={styles.vsBlock}>
                <div style={styles.vsBlockHeader}>
                  <h2 style={styles.vsBlockTitle}>서울 여행정보</h2>
                  <button
                    type="button"
                    style={styles.vsInlineBtn}
                    onClick={() => {
                      setCategoryMode("theme");
                      setSelectedSubItem("고궁/문화유산");
                      setPage("explore");
                    }}
                  >
                    테마별 명소 더보기 →
                  </button>
                </div>
                <div style={styles.vsGrid3}>
                  {homeTravel.map((info) => (
                    <div key={info.id} style={styles.vsCard}>
                      <SpotImage
                        src={info.imageUrl}
                        title={info.title}
                        subtitle={info.tag}
                        accent="#14532d"
                        style={styles.cardThumb}
                      />
                      <span style={styles.vsTagGreen}>{info.tag}</span>
                      <strong style={styles.vsCardTitle}>{info.title}</strong>
                      <p style={styles.vsCardDesc}>{info.summary}</p>
                      <div style={styles.vsCardFooter}>
                        {info.relatedSpotId ? (
                          <button
                            type="button"
                            style={styles.vsMiniAction}
                            onClick={() => {
                              setActiveMapSpotId(info.relatedSpotId);
                              setPage("map");
                            }}
                          >
                            지도에서 혼잡도 보기
                          </button>
                        ) : null}
                        <a
                          href={info.url}
                          target="_blank"
                          rel="noreferrer"
                          style={styles.vsExtSmall}
                        >
                          원문 ↗
                        </a>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div style={styles.vsBlock}>
                <div style={styles.vsBlockHeader}>
                  <h2 style={styles.vsBlockTitle}>서울 기사소개</h2>
                  <button
                    type="button"
                    style={styles.vsInlineBtn}
                    onClick={() => {
                      setCategoryMode("keyword");
                      setSelectedSubItem("기사");
                      setPage("explore");
                    }}
                  >
                    기사 키워드 명소 보기 →
                  </button>
                </div>
                <div style={styles.vsGrid3}>
                  {homeArticles.map((article) => (
                    <a
                      key={article.id}
                      href={article.url}
                      target="_blank"
                      rel="noreferrer"
                      style={styles.vsCardLink}
                    >
                      <SpotImage
                        src={article.imageUrl}
                        title={article.title}
                        subtitle={article.badge}
                        accent="#78350f"
                        style={styles.cardThumb}
                      />
                      <span style={styles.vsTagAmber}>{article.badge}</span>
                      <strong style={styles.vsCardTitle}>{article.title}</strong>
                      <p style={styles.vsCardDesc}>{article.summary}</p>
                    </a>
                  ))}
                </div>
              </div>
            </div>
          </section>
        </div>
      )}

      {/* 서브 페이지들 */}
      {page !== "home" && (
        <main style={styles.main}>
          {page === "explore" && (
            <section style={styles.card}>
              <div style={styles.exploreHeader}>
                <div>
                  <span style={styles.tagBadge}>
                    {categoryMode === "keyword" ? "키워드별 소개" : "테마별 소개"}
                  </span>
                  <h2 style={styles.pageTitle}>
                    {selectedSubItem || "전체"} 명소 추천
                  </h2>
                  {categoryMode === "keyword" && KEYWORD_NOTES[selectedSubItem] && (
                    <p style={styles.heroDesc}>{KEYWORD_NOTES[selectedSubItem]}</p>
                  )}
                </div>
              </div>

              <div style={styles.subTabRow}>
                {(categoryMode === "keyword" ? KEYWORD_SUBITEMS : THEME_SUBITEMS).map(
                  (sub) => (
                    <button
                      key={sub}
                      type="button"
                      style={{
                        ...styles.subTabBtn,
                        display: "inline-flex",
                        alignItems: "center",
                        gap: "6px",
                        ...(selectedSubItem === sub ? styles.subTabBtnActive : {}),
                      }}
                      onClick={() => {
                        setSelectedSubItem(sub);
                        setSelectedQuickFilter(categoryMode === "keyword" ? defaultFilterFor(sub) : "ALL");
                      }}
                    >
                      <SubThumb url={repImages[sub]} label={sub} size={22} />
                      {sub}
                    </button>
                  )
                )}
              </div>

              {exploreChips.length > 0 && (
              <div style={styles.filterBtnRow}>
                {exploreChips.map((btn) => (
                  <button
                    key={btn.id}
                    type="button"
                    style={{
                      ...styles.filterChip,
                      ...((categoryMode === "keyword" ? selectedQuickFilter : themeSort) === btn.id ? styles.filterChipActive : {}),
                    }}
                    onClick={() => (categoryMode === "keyword" ? setSelectedQuickFilter(btn.id) : setThemeSort(btn.id))}
                  >
                    {btn.label}
                  </button>
                ))}
              </div>
            )}

              <p style={styles.spotMeta}>
                {exploreLabel}
                {categoryMode === "theme" && explore.data ? ` · 총 ${filteredAttractions.length}곳 · 정렬 기준: ${themeSort}` : ""}
              </p>
              <div style={styles.spotGrid}>
                {filteredAttractions.length === 0 ? (
                  <div style={styles.emptyBox}>
                    {explore.data === null && !explore.error ? "불러오는 중…" : (explore.data && explore.data.notice) || "선택한 조건에 해당하는 명소가 없습니다. ‘전체 보기’를 눌러보세요."}
                  </div>
                ) : (
                  visibleSpots.map((spot) => {
                    const picked = selectedSpotIds.includes(spot.id);
                    return (
                      <div key={spot.id} style={styles.spotCard} onClick={() => track("click_area", { area_cd: spot.id, page: "/explore", element: "spot_card" })}>
                        <SpotImage
                          src={spot.imageUrl}
                          title={spot.name}
                          subtitle={`${spot.district} · 혼잡도 ${spot.congestionLevel}`}
                          accent={spot.congestionLevel === "혼잡" ? "#991b1b" : "#1e3a8a"}
                          style={styles.spotThumb}
                        />
                        <div style={styles.spotTopRow}>
                          <div>
                            <strong style={styles.spotName}>{spot.name}</strong>
                            <span style={styles.districtText}> · {spot.district}</span>
                          </div>
                          <span
                            style={{
                              ...styles.levelBadge,
                              ...badgeStyleByCongestion(spot.congestionLevel),
                            }}
                          >
                            혼잡도 {spot.congestionLevel} ({spot.populationIndex})
                          </span>
                        </div>

                        <p style={styles.spotMeta}>
                          테마: <strong>{spot.theme}</strong> | 선호 연령:{" "}
                          <strong>{(spot.preferredAges || []).join(", ") || "집계 중"}</strong>
                        </p>
                        {spot.weatherTag && <p style={styles.spotDetailLine}>🌤 {spot.weatherTag}</p>}
                        {spot.commercialTag && <p style={styles.spotDetailLine}>🛍 {spot.commercialTag}</p>}
                        {spot.article ? (
                          <p style={styles.spotDetailLine}>
                            📰{" "}
                            <a href={spot.article.url} target="_blank" rel="noreferrer" style={{ color: "inherit" }}>
                              {spot.article.title}
                            </a>
                            {spot.article.published ? ` (${spot.article.published})` : ""}
                          </p>
                        ) : spot.articleTitle ? (
                          <p style={styles.spotDetailLine}>📰 {spot.articleTitle}</p>
                        ) : (
                          <p style={{ ...styles.spotDetailLine, opacity: 0.6 }}>📰 이 장소를 소개한 기사가 없습니다</p>
                        )}
                        {spot.metric && <p style={styles.spotDetailLine}>📊 {spot.metric}</p>}
                        <p style={styles.spotSummary}>{spot.summary}</p>

                        {isLoggedIn && (
                          <button
                            type="button"
                            style={{
                              ...styles.smallActionBtn,
                              ...(picked ? styles.smallActionBtnSelected : {}),
                            }}
                            onClick={() => handleToggleSpot(spot.id)}
                          >
                            {picked ? "✓ 내 명소로 선택됨" : "+ 내 명소로 선택"}
                          </button>
                        )}
                      </div>
                    );
                  })
                )}
              </div>

              {categoryMode === "theme" && filteredAttractions.length > 10 && (
                <div style={styles.filterBtnRow}>
                  {Array.from({ length: Math.ceil(filteredAttractions.length / 10) }, (_, k) => k + 1).map((n) => (
                    <button
                      key={n}
                      type="button"
                      style={{ ...styles.filterChip, ...(themePage === n ? styles.filterChipActive : {}) }}
                      onClick={() => setThemePage(n)}
                    >
                      {n}
                    </button>
                  ))}
                </div>
              )}
            </section>
          )}

          {page === "map" && (
            <section style={styles.card}>
              <div style={styles.exploreHeader}>
                <div>
                  <span style={styles.tagBadge}>
                    {liveItems.length ? `실시간 혼잡도 지도 · ${liveTs} 기준 · ${liveLabel}` : "예시 지도 (샘플 데이터)"}
                  </span>
                  <h2 style={styles.pageTitle}>서울 실시간 혼잡도 확인</h2>
                </div>
                <div style={styles.extLinkGroup}>
                  <a
                    href="https://data.seoul.go.kr/SeoulRtd/map"
                    target="_blank"
                    rel="noreferrer"
                    style={styles.extLink}
                  >
                    서울열린데이터광장 맵 ↗
                  </a>
                  <a
                    href="https://crowd.pubax.org/"
                    target="_blank"
                    rel="noreferrer"
                    style={styles.extLink}
                  >
                    Pubax 혼잡도 보기 ↗
                  </a>
                </div>
              </div>

              <div style={styles.mapLayout}>
                <SeoulLeafletMap
                  spots={mapSpots}
                  activeSpotId={activeMapSpot.id}
                  onSelectSpot={setActiveMapSpotId}
                />

                <div style={styles.mapSidePanel}>
                  <h3 style={styles.subHeading}>선택 구역 실시간 혼잡도</h3>
                  <div style={styles.selectedSpotBox}>
                    <SpotImage
                      src={activeMapSpot.imageUrl}
                      title={activeMapSpot.name}
                      subtitle={activeMapSpot.district}
                      accent={activeMapSpot.congestionLevel === "혼잡" ? "#991b1b" : "#1e3a8a"}
                      style={styles.spotThumb}
                    />
                    <div style={styles.spotTopRow}>
                      <strong style={styles.spotName}>{activeMapSpot.name}</strong>
                      <span
                        style={{
                          ...styles.levelBadge,
                          ...badgeStyleByCongestion(activeMapSpot.congestionLevel),
                        }}
                      >
                        {activeMapSpot.congestionLevel}
                      </span>
                    </div>
                    <p style={styles.spotMeta}>
                      자치구·유형: {activeMapSpot.district} · 추정 인구:{" "}
                      {activeMapSpot.popText || activeMapSpot.populationIndex}
                    </p>
                    <p style={styles.spotSummary}>{activeMapSpot.summary}</p>
                    <PlaceExtras spot={activeMapSpot} />
                  </div>

                  <div style={{ marginTop: "14px" }}>
                    <div style={styles.dropdownHint}>지역 선택 (빨간색 원 = 혼잡 구역)</div>
                    <div style={styles.miniSpotList}>
                      {mapSpots.slice(0, 24).map((s) => (
                        <button
                          key={s.id}
                          type="button"
                          style={{
                            ...styles.miniSpotBtn,
                            ...(s.id === activeMapSpot.id ? styles.miniSpotBtnActive : {}),
                          }}
                          onClick={() => setActiveMapSpotId(s.id)}
                        >
                          {s.name.split("(")[0]} · {s.congestionLevel}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </section>
          )}

          {page === "recommend" && (
            <section style={styles.card}>
              <span style={styles.tagBadge}>오늘의 명소 추천</span>
              <h2 style={styles.pageTitle}>지금 가기 좋은 명소 추천</h2>
              <p style={styles.heroDesc}>
                혼잡·한산, 테마, 유행 버튼으로 명소를 골라 보세요. 명소를 하나 고르고 '선택한 위치 근처' 버튼을 누르면 그 명소 반경 {NEAR_KM}km 안의 명소를 추천해 드려요.
              </p>
              <SpotPicker
                spots={spotsAll}
                selectedIds={selectedSpotIds}
                onToggle={handleToggleSpot}
                canSelect={isLoggedIn}
                onOpen={(s) => { setActiveMapSpotId(s.id); setPage("map"); }}
                withNear
                onSearch={(k) => track("search", { keyword: k, page: "/recommend" })}
              />
              {isLoggedIn && bmError && <p style={{ color: "#b91c1c", fontSize: "13px" }}>{bmError}</p>}
              {isLoggedIn && selectedSpotIds.length > 0 && (
                <div style={{ marginTop: "16px" }}>
                  <button type="button" style={styles.primaryBtn} onClick={() => { setPage("curation"); window.scrollTo({ top: 0 }); }}>
                    선택한 {selectedSpotIds.length}곳으로 나만의 동선 보기 →
                  </button>
                </div>
              )}
            </section>
          )}

          {page === "curation" && isLoggedIn && (
            <section style={styles.card}>
              <span style={styles.tagBadge}>
                VisitSeoul Curation 스타일 · 나만의 동선 추천
              </span>
              <h2 style={styles.pageTitle}>
                {userProfile.name}님의 나만의 서울 동선 만들기
              </h2>
              <p style={styles.heroDesc}>
                명소를 고르고 <strong>동선 추천받기</strong>를 누르면 방문 순서를 제안해드려요. 1곳만 골라도 함께 갈 명소를 추천받을 수 있어요.
                (현재 {selectedSpotIds.length}곳 선택됨)
              </p>

              <SpotPicker
                spots={spotsAll}
                selectedIds={selectedSpotIds}
                onToggle={handleToggleSpot}
                canSelect
                withStart
                startId={startSpotId}
                onSetStart={handleSetStart}
                onSearch={(k) => track("search", { keyword: k, page: "/curation" })}
              />
              {bmError && <p style={{ color: "#b91c1c", fontSize: "13px" }}>{bmError}</p>}

              <div style={styles.routeResultBox}>
                <h3 style={styles.subHeading}>추천 동선 결과</h3>
                <p style={styles.spotMeta}>
                  <CoinIcon /> 보유 토큰 {tokens ?? "-"}개 · 동선 추천 누적 {routeCount}회
                </p>
                <p style={{ margin: "4px 0 10px", fontSize: "13px", color: routeCount >= FREE_ROUTES ? "#b91c1c" : "#92400e" }}>
                  ※ 3곳 이하 동선 추천은 누적 {FREE_ROUTES}회까지 무료이며, {FREE_ROUTES + 1}회째부터는 추천 1회마다 토큰 1개가 사용됩니다. 4곳 이상 동선은 처음부터 추천 1회에 토큰 1개가 사용됩니다.
                </p>
                {bmError && <p style={{ color: "#b91c1c", fontSize: "13px" }}>{bmError}</p>}
                <p style={styles.spotMeta}>
                  선택한 명소 {selectedSpotIds.length}곳{startSpotObj ? ` · 출발: ${startSpotObj.name}` : ""}
                </p>
                {selectedSpotIds.length === 0 ? (
                  <p style={styles.warnText}>동선을 추천받으려면 명소를 1개 이상 선택해주세요.</p>
                ) : (
                  <div style={{ margin: "0 0 12px" }}>
                    <div style={{ display: "flex", gap: "14px", alignItems: "center", flexWrap: "wrap" }}>
                      <button type="button" style={styles.primaryBtn} onClick={handleRecommendClick} disabled={routeBusy || (needToken && !tokens)}>
                        {needToken ? <><CoinIcon /> 토큰 1개 사용하고 동선 추천받기</> : "동선 추천받기"} ({selectedSpotIds.length}곳)
                      </button>
                      <label style={{ fontSize: "13px", color: "#374151", cursor: "pointer" }}>
                        <input type="checkbox" checked={showTransit} onChange={(e) => setShowTransit(e.target.checked)} /> 이동 수단 비교 (지하철/버스, 추정)
                      </label>
                    </div>
                    {needToken && !tokens && <p style={{ margin: "8px 0 0", color: "#b91c1c", fontSize: "13px" }}>토큰이 부족합니다.</p>}
                    {routeCount >= FREE_ROUTES && (
                      <p style={{ margin: "8px 0 0", color: "#b91c1c", fontSize: "13px" }}>
                        무료 추천 {FREE_ROUTES}회를 모두 사용했습니다. 이번 추천부터 토큰 1개가 차감됩니다.
                      </p>
                    )}
                    {routeCount < FREE_ROUTES && selectedSpotIds.length > FREE_STOPS && (
                      <p style={{ margin: "8px 0 0", color: "#92400e", fontSize: "13px" }}>
                        선택한 명소가 {selectedSpotIds.length}곳이라 이번 추천에는 토큰 1개가 사용됩니다. 제외 옵션을 써도 선택한 개수 기준으로 사용됩니다.
                      </p>
                    )}
                    {routeCount < FREE_ROUTES && routeCount >= FREE_ROUTES - 3 && selectedSpotIds.length <= FREE_STOPS && (
                      <p style={{ margin: "8px 0 0", color: "#92400e", fontSize: "13px" }}>
                        무료 추천이 {FREE_ROUTES - routeCount}회 남았습니다. {FREE_ROUTES}회를 넘기면 토큰이 사용됩니다.
                      </p>
                    )}
                    {showTransit && (
                      <p style={{ margin: "8px 0 0", color: "#6b7280", fontSize: "12px" }}>
                        ※ 주변 지하철역·버스정류장 유무와 직선거리로 계산한 추정 시간이며, 실제 길찾기 결과가 아닙니다.
                      </p>
                    )}
                  </div>
                )}

                {routeMenu === "single" && selectedSpotIds.length === 1 && (
                  <div style={{ margin: "0 0 14px", padding: "14px", border: "1px solid #bfdbfe", background: "#eff6ff", borderRadius: 10 }}>
                    <p style={{ margin: "0 0 10px", fontSize: "14px" }}>
                      <strong>{userSelectedSpots[0] ? userSelectedSpots[0].name : "선택한 명소"}</strong>와 함께 갈 명소를 2곳 더해 동선을 만들어 드려요. (이 명소에서 가까운 곳 기준)
                    </p>
                    <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                      {[["quiet", "근처 한산한 명소 추천받기"], ["busy", "근처 혼잡한 명소 추천받기"], ["theme", "같은 테마 명소 추천받기"], ["young", "유행하는 명소 추천받기"]].map(([k, label]) => (
                        <button key={k} type="button" style={styles.secondaryBtn} disabled={routeBusy} onClick={() => handleAddOn(k)}>{label}</button>
                      ))}
                    </div>
                    <p style={{ margin: "10px 0 0", fontSize: "12px", color: "#6b7280" }}>고른 명소는 선택 목록에 추가됩니다. 직접 다른 명소를 더 골라도 돼요.</p>
                  </div>
                )}
                {routeMenu === "many" && selectedSpotIds.length >= 4 && (
                  <div style={{ margin: "0 0 14px", padding: "14px", border: "1px solid #bfdbfe", background: "#eff6ff", borderRadius: 10 }}>
                    <p style={{ margin: "0 0 10px", fontSize: "14px" }}>
                      선택한 {selectedSpotIds.length}곳으로 동선을 만들어요. 일부를 빼고 추천받을 수도 있어요.{startSpotObj ? ` (출발지 ${startSpotObj.name}은 제외되지 않아요)` : ""}
                    </p>
                    <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                      <button type="button" style={styles.primaryBtn} disabled={routeBusy || !tokens} onClick={() => runRoute({ spotsToUse: userSelectedSpots, selection: selectedSpotIds, selectionSize: selectedSpotIds.length, startCode: startSpotId })}>
                        그대로 추천받기
                      </button>
                      <button type="button" style={styles.secondaryBtn} disabled={routeBusy || !tokens} onClick={() => handleExclude("noquiet")}>한산한 명소 제외하고 추천받기</button>
                      <button type="button" style={styles.secondaryBtn} disabled={routeBusy || !tokens} onClick={() => handleExclude("nobusy")}>혼잡한 명소 제외하고 추천받기</button>
                      {startSpotObj && (
                        <button type="button" style={styles.secondaryBtn} disabled={routeBusy || !tokens} onClick={() => handleExclude("near")}>출발지에서 가까운 명소만 추천받기</button>
                      )}
                    </div>
                    <p style={{ margin: "10px 0 0", fontSize: "12px", color: "#6b7280" }}>
                      한산 = 여유·보통, 혼잡 = 약간 붐빔·붐빔 기준이며, 모두 제외되면 무작위 명소가 남아요. 출발지 기준 가까운 명소는 5km 이내입니다.
                    </p>
                    {!tokens && <p style={{ margin: "6px 0 0", fontSize: "13px", color: "#b91c1c" }}>토큰이 부족합니다.</p>}
                  </div>
                )}

                {routeShown && routeOwned && routeSteps.length > 0 && (
                  <div>
                    {!sameSelection && (
                      <p style={{ margin: "0 0 8px", color: "#92400e", fontSize: "13px" }}>
                        선택한 명소가 바뀌었습니다. 아래는 이전 추천 결과이며, 새로 받으려면 위 버튼을 눌러 주세요.
                      </p>
                    )}
                    {routeResult.note && <p style={{ margin: "0 0 8px", color: "#1d4ed8", fontSize: "13px" }}>{routeResult.note}</p>}
                    <div style={styles.routeSummaryBanner}>{routeSummary}</div>

                    <ol style={styles.routeTimeline}>
                      {routeSteps.map((step, idx) => (
                        <li key={step.id} style={styles.routeStepItem}>
                          <div style={styles.routeStepBadge}>{step.label}</div>
                          <div>
                            <strong>{step.name}</strong> ({step.level}) —{" "}
                            <span style={styles.spotMeta}>{step.note}</span>
                            {step.move && <div style={styles.moveNote}>↳ {step.move}</div>}
                            {showTransit && idx > 0 && transitText(routeSteps[idx - 1], step) && (
                              <div style={{ ...styles.moveNote, color: "#1d4ed8" }}>🚇 {transitText(routeSteps[idx - 1], step)}</div>
                            )}
                          </div>
                        </li>
                      ))}
                    </ol>

                    {tokens !== null && tokens < 1 ? (
                      <div style={{ marginTop: "14px", padding: "16px", border: "1px dashed #fcd34d", background: "#fffbeb", borderRadius: 10, textAlign: "center", fontSize: 14 }}>
                        <CoinIcon size={22} /> <strong>토큰이 부족해서 추천 동선 지도를 볼 수 없어요.</strong>
                        <p style={{ margin: "6px 0 0", color: "#92400e", fontSize: "13px" }}>
                          토큰을 충전하면 지도에서 동선을 한눈에 확인할 수 있습니다.
                        </p>
                      </div>
                    ) : (
                      <div className="an" style={{ marginTop: "14px" }}>
                        <style>{MAP_CSS}</style>
                        <p className="sub">추천 동선 지도</p>
                        <CourseMap steps={routeSteps} />
                        <Legend items={Object.entries(LVL_COLOR).map(([name, color]) => ({ name, color }))} />
                      </div>
                    )}
                  </div>
                )}
              </div>
            </section>
          )}

          {page === "mypage" && isLoggedIn && (
            <section style={styles.card}>
              <div style={styles.exploreHeader}>
                <div>
                  <span style={styles.tagBadge}>회원 전용 · 마이페이지</span>
                  <h2 style={styles.pageTitle}>{userProfile.name}님의 마이페이지</h2>
                </div>
                <button
                  type="button"
                  style={styles.primaryBtn}
                  onClick={() => setPage("curation")}
                >
                  나만의 동선
                </button>
              </div>

              <div style={styles.myProfileGrid}>
                <div style={styles.statBox}>
                  <div style={styles.statLabel}>회원 아이디</div>
                  <div style={styles.statValue}>{userProfile.loginId || userProfile.userId}</div>
                </div>
                <div style={styles.statBox}>
                  <div style={styles.statLabel}>닉네임 / 이메일</div>
                  <div style={styles.statValue}>{userProfile.name}</div>
                  <p style={styles.spotSummary}>{userProfile.email}</p>
                </div>
                <div style={styles.statBox}>
                  <div style={styles.statLabel}>가입일 · 선택한 명소</div>
                  <div style={styles.statValue}>{selectedSpotIds.length}곳 선택됨</div>
                  <p style={styles.spotSummary}>가입일자: {userProfile.joinedAt}</p>
                  <p style={styles.spotSummary}>보유 토큰: <CoinIcon /> {tokens ?? "-"}개</p>
                </div>
              </div>

              <div style={styles.mySpotSection}>
                <h3 style={styles.subHeading}>나의 관심 명소</h3>
                <p style={styles.spotMeta}>
                  명소를 검색해서 추가하고, 필요 없는 명소는 해제하세요. 저장된 명소는 <strong>나만의 동선</strong>과 자동으로 연결되며 새로고침해도 유지됩니다.
                </p>
                <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center", margin: "12px 0" }}>
                  <input
                    value={myQuery}
                    onChange={(e) => setMyQuery(e.target.value)}
                    onBlur={() => myQuery.trim() && track("search", { keyword: myQuery.trim(), page: "/mypage" })}
                    placeholder="추가할 명소·자치구 검색 (예: 성수, 마포구)"
                    style={{ width: "100%", maxWidth: 360, padding: "9px 12px", border: "1px solid #cbd5e1", borderRadius: 8, font: "inherit" }}
                  />
                </div>
                {bmError && <p style={{ color: "#b91c1c", fontSize: "13px" }}>{bmError}</p>}

                {myQuery.trim() && !mySearch.pending && mySearchResults.length > 0 && (
                  <p style={styles.spotMeta}>검색 결과 {mySearchResults.length}곳{searchNote(mySearch, mySearchResults.length)}</p>
                )}
                {myQuery.trim() && (
                  <div style={styles.curationPickGrid}>
                    {mySearchResults.length === 0 ? (
                      <p style={styles.spotMeta}>검색 결과가 없습니다.</p>
                    ) : (
                      mySearchResults.map((spot) => {
                        const isSelected = selectedSpotIds.includes(spot.id);
                        return (
                          <button
                            key={spot.id}
                            type="button"
                            onClick={() => handleToggleSpot(spot.id)}
                            style={{ ...styles.curationPickCard, ...(isSelected ? styles.curationPickCardActive : {}) }}
                          >
                            <SpotImage src={spot.imageUrl} title={spot.name} subtitle={spot.district} accent="#1e3a8a" style={styles.miniThumb} />
                            <div style={styles.spotTopRow}>
                              <strong>{spot.name}</strong>
                              <span style={styles.selectPill}>{isSelected ? "✓ 추가됨 (해제)" : "+ 추가"}</span>
                            </div>
                            <div style={styles.spotMeta}>{spot.district} · {spot.theme} · 혼잡도 {spot.congestionLevel}</div>
                          </button>
                        );
                      })
                    )}
                  </div>
                )}

                <div style={styles.routeResultBox}>
                  <h4 style={styles.subHeading}>내가 선택한 명소 ({userSelectedSpots.length}곳)</h4>
                  {userSelectedSpots.length === 0 ? (
                    <p style={styles.spotMeta}>아직 선택한 명소가 없습니다. 위 검색창에서 명소를 찾아 추가해보세요.</p>
                  ) : (
                    <div style={styles.curationPickGrid}>
                      {userSelectedSpots.map((spot) => (
                        <div key={spot.id} style={{ ...styles.curationPickCard, ...styles.curationPickCardActive }}>
                          <SpotImage src={spot.imageUrl} title={spot.name} subtitle={spot.district} accent="#1e3a8a" style={styles.miniThumb} />
                          <div style={styles.spotTopRow}>
                            <strong>{spot.name}</strong>
                            <button type="button" style={styles.smallActionBtn} onClick={() => handleToggleSpot(spot.id)}>
                              ✕ 해제
                            </button>
                          </div>
                          <div style={styles.spotMeta}>{spot.district} · 혼잡도 {spot.congestionLevel}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </section>
          )}
        </main>
      )}

      {authModal && (
        <div style={styles.modalBackdrop} onClick={() => setAuthModal(null)}>
          <div style={styles.modalCard} onClick={(e) => e.stopPropagation()}>
            <h3 style={styles.subHeading}>
              {authModal === "login" ? "로그인" : "회원가입"}
            </h3>
            <p style={styles.spotMeta}>
              {authModal === "signup"
                ? "가입 후 마이페이지에서 회원 정보 조회 및 관심 명소 선택이 가능합니다."
                : "로그인하면 나만의 동선 및 마이페이지를 이용할 수 있습니다."}
            </p>
            <form onSubmit={handleAuthSubmit} style={styles.modalForm}>
              {authModal === "login" && (
                <label style={styles.inputLabel}>
                  이메일
                  <input
                    type="email"
                    placeholder="example@seoul.kr"
                    value={emailInput}
                    onChange={(e) => setEmailInput(e.target.value)}
                    style={styles.textInput}
                  />
                </label>
              )}
              {authModal === "signup" && (
                <>
                  <label style={styles.inputLabel}>
                    닉네임
                    <input
                      type="text"
                      placeholder="예: 경복궁산책러"
                      value={nameInput}
                      onChange={(e) => setNameInput(e.target.value)}
                      style={styles.textInput}
                    />
                  </label>
                  <label style={styles.inputLabel}>
                    이메일
                    <input
                      type="email"
                      placeholder="example@seoul.kr"
                      value={emailInput}
                      onChange={(e) => setEmailInput(e.target.value)}
                      style={styles.textInput}
                    />
                  </label>
                  <label style={styles.inputLabel}>
                    연령대
                    <select value={ageInput} onChange={(e) => setAgeInput(e.target.value)} style={styles.textInput}>
                      <option value="10">10대</option>
                      <option value="20">20대</option>
                      <option value="30">30대</option>
                      <option value="40">40대</option>
                      <option value="50plus">50대 이상</option>
                    </select>
                  </label>
                </>
              )}
              <label style={styles.inputLabel}>
                비밀번호
                <input
                  type="password"
                  placeholder="비밀번호"
                  value={pwInput}
                  onChange={(e) => setPwInput(e.target.value)}
                  style={styles.textInput}
                />
              </label>
              {authError && (
                <p role="alert" style={{ color: "#b91c1c", fontSize: "13px", margin: "0 0 4px" }}>{authError}</p>
              )}
              <div style={styles.modalActions}>
                <button
                  type="button"
                  style={styles.secondaryBtn}
                  onClick={() => setAuthModal(null)}
                >
                  취소
                </button>
                <button type="submit" style={styles.primaryBtn} disabled={authBusy}>
                  {authModal === "login" ? "로그인 완료" : "회원가입 후 마이페이지 이동"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

const styles = {
  pageWrapper: {
    minHeight: "100vh",
    backgroundColor: "#f3f4f6",
    color: "#111827",
    fontFamily:
      '-apple-system, BlinkMacSystemFont, "Pretendard", "Noto Sans KR", sans-serif',
  },
  header: {
    position: "sticky",
    top: 0,
    zIndex: 1000,
    backgroundColor: "#ffffff",
    borderBottom: "1px solid #e5e7eb",
    boxShadow: "0 1px 4px rgba(0,0,0,0.04)",
  },
  headerInner: {
    maxWidth: "1200px",
    margin: "0 auto",
    padding: "12px 20px",
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: "12px",
    flexWrap: "wrap",
  },
  brandBtn: {
    fontSize: "24px",
    fontWeight: 800,
    color: "#111827",
    background: "none",
    border: "none",
    cursor: "pointer",
    padding: 0,
    letterSpacing: "-0.5px",
  },
  navGroup: {
    display: "flex",
    alignItems: "center",
    gap: "6px",
    flexWrap: "wrap",
  },
  dropdownWrap: {
    position: "relative",
  },
  navBtn: {
    backgroundColor: "transparent",
    border: "1px solid transparent",
    borderRadius: "8px",
    padding: "8px 12px",
    fontSize: "14px",
    fontWeight: 600,
    color: "#374151",
    cursor: "pointer",
  },
  navBtnActive: {
    backgroundColor: "#eff6ff",
    color: "#1d4ed8",
    borderColor: "#bfdbfe",
  },
  dropdownMenu: {
    position: "absolute",
    top: "calc(100% + 6px)",
    left: 0,
    minWidth: "160px",
    backgroundColor: "#ffffff",
    border: "1px solid #e5e7eb",
    borderRadius: "10px",
    boxShadow: "0 10px 25px rgba(0,0,0,0.12)",
    padding: "6px",
    zIndex: 1100,
    display: "flex",
    flexDirection: "column",
    gap: "2px",
  },
  dropdownHint: {
    fontSize: "11px",
    color: "#6b7280",
    padding: "4px 6px",
    fontWeight: 600,
  },
  dropdownItem: {
    textAlign: "left",
    background: "none",
    border: "none",
    borderRadius: "6px",
    padding: "8px 10px",
    fontSize: "13px",
    fontWeight: 500,
    color: "#1f2937",
    cursor: "pointer",
  },
  dropdownDivider: {
    height: "1px",
    backgroundColor: "#e5e7eb",
    margin: "4px 0",
  },
  authGroup: {
    display: "flex",
    alignItems: "center",
    gap: "8px",
  },
  userChipBtn: {
    fontSize: "12px",
    fontWeight: 700,
    color: "#1d4ed8",
    backgroundColor: "#eff6ff",
    border: "1px solid #bfdbfe",
    padding: "5px 11px",
    borderRadius: "999px",
    cursor: "pointer",
  },
  outlineAuthBtn: {
    backgroundColor: "#ffffff",
    color: "#111827",
    border: "1px solid #d1d5db",
    borderRadius: "20px",
    padding: "6px 14px",
    fontSize: "13px",
    fontWeight: 600,
    cursor: "pointer",
  },
  solidAuthBtn: {
    backgroundColor: "#111827",
    color: "#ffffff",
    border: "1px solid #111827",
    borderRadius: "20px",
    padding: "6px 14px",
    fontSize: "13px",
    fontWeight: 600,
    cursor: "pointer",
  },
  // VisitSeoul 스타일 우측 사이드 배너 (패널 폭 280px)
  sideBannerWrap: {
    position: "fixed",
    right: 0,
    top: "140px",
    zIndex: 1500,
    display: "flex",
    alignItems: "flex-start",
    transition: "transform 0.25s ease",
  },
  sideBannerTab: {
    writingMode: "vertical-rl",
    textOrientation: "mixed",
    backgroundColor: "#111827",
    color: "#ffffff",
    border: "1px solid #374151",
    borderRight: "none",
    borderTopLeftRadius: "12px",
    borderBottomLeftRadius: "12px",
    padding: "12px 8px",
    fontSize: "12px",
    fontWeight: 700,
    cursor: "pointer",
    display: "flex",
    alignItems: "center",
    gap: "6px",
    boxShadow: "-4px 4px 14px rgba(0,0,0,0.16)",
  },
  sideBannerTabDot: {
    width: "7px",
    height: "7px",
    borderRadius: "50%",
    backgroundColor: "#ef4444",
    display: "inline-block",
  },
  sideBannerPanel: {
    width: "280px",
    backgroundColor: "#ffffff",
    border: "1px solid #d1d5db",
    borderRight: "none",
    borderBottomLeftRadius: "14px",
    padding: "14px",
    boxShadow: "-8px 8px 24px rgba(0,0,0,0.16)",
  },
  sideBannerHeader: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start",
    paddingBottom: "10px",
    borderBottom: "1px solid #e5e7eb",
    marginBottom: "10px",
  },
  sideBannerTitle: {
    fontSize: "15px",
    fontWeight: 800,
    color: "#111827",
  },
  sideBannerSub: {
    fontSize: "11px",
    color: "#6b7280",
    marginTop: "2px",
  },
  sideCloseBtn: {
    background: "none",
    border: "none",
    fontSize: "14px",
    color: "#6b7280",
    cursor: "pointer",
    padding: "2px 6px",
  },
  top5List: {
    listStyle: "none",
    margin: 0,
    padding: 0,
    display: "flex",
    flexDirection: "column",
    gap: "6px",
  },
  top5ItemBtn: {
    width: "100%",
    display: "flex",
    alignItems: "center",
    gap: "8px",
    padding: "8px",
    borderRadius: "10px",
    border: "1px solid #e5e7eb",
    backgroundColor: "#f9fafb",
    cursor: "pointer",
    textAlign: "left",
  },
  top5Rank: {
    width: "20px",
    height: "20px",
    borderRadius: "999px",
    backgroundColor: "#dc2626",
    color: "#ffffff",
    fontSize: "11px",
    fontWeight: 800,
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
  },
  top5Info: {
    flex: 1,
    minWidth: 0,
    display: "flex",
    flexDirection: "column",
  },
  top5Name: {
    fontSize: "12px",
    color: "#111827",
    overflow: "hidden",
    textOverflow: "ellipsis",
    whiteSpace: "nowrap",
  },
  top5District: {
    fontSize: "10px",
    color: "#6b7280",
  },
  sideMapLinkBtn: {
    width: "100%",
    marginTop: "10px",
    padding: "8px 10px",
    borderRadius: "8px",
    border: "none",
    backgroundColor: "#1d4ed8",
    color: "#ffffff",
    fontSize: "12px",
    fontWeight: 700,
    cursor: "pointer",
  },
  topHalfHero: {
    width: "100%",
    height: "50vh",
    minHeight: "300px",
    maxHeight: "480px",
    overflow: "hidden",
    backgroundColor: "#0f172a",
  },
  topHalfHeroImg: {
    width: "100%",
    height: "100%",
    objectFit: "cover",
    display: "block",
  },
  bottomHalfSection: {
    backgroundColor: "#ffffff",
    borderTop: "1px solid #e5e7eb",
    padding: "32px 20px 56px",
  },
  bottomHalfInner: {
    maxWidth: "1200px",
    margin: "0 auto",
    display: "flex",
    flexDirection: "column",
    gap: "32px",
  },
  vsBlock: {
    display: "flex",
    flexDirection: "column",
    gap: "14px",
  },
  vsBlockHeader: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    borderBottom: "2px solid #111827",
    paddingBottom: "8px",
  },
  vsBlockTitle: {
    fontSize: "20px",
    fontWeight: 800,
    margin: 0,
    letterSpacing: "-0.4px",
  },
  vsMoreLink: {
    fontSize: "13px",
    fontWeight: 600,
    color: "#2563eb",
    textDecoration: "none",
  },
  vsInlineBtn: {
    fontSize: "13px",
    fontWeight: 600,
    color: "#2563eb",
    background: "none",
    border: "none",
    cursor: "pointer",
    padding: 0,
  },
  vsGrid4: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
    gap: "14px",
  },
  vsGrid3: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
    gap: "16px",
  },
  cardThumb: {
    width: "100%",
    height: "152px",
    objectFit: "cover",
    borderRadius: "8px",
    display: "block",
    backgroundColor: "#e2e8f0",
  },
  spotThumb: {
    width: "100%",
    height: "156px",
    objectFit: "cover",
    borderRadius: "8px",
    display: "block",
    backgroundColor: "#e2e8f0",
  },
  miniThumb: {
    width: "100%",
    height: "108px",
    objectFit: "cover",
    borderRadius: "8px",
    display: "block",
    backgroundColor: "#e2e8f0",
  },
  vsCardLink: {
    textDecoration: "none",
    color: "inherit",
    border: "1px solid #e5e7eb",
    borderRadius: "12px",
    padding: "14px",
    backgroundColor: "#f9fafb",
    display: "flex",
    flexDirection: "column",
    gap: "8px",
  },
  vsCard: {
    border: "1px solid #e5e7eb",
    borderRadius: "12px",
    padding: "14px",
    backgroundColor: "#ffffff",
    display: "flex",
    flexDirection: "column",
    gap: "8px",
  },
  vsCategoryPill: {
    alignSelf: "flex-start",
    fontSize: "11px",
    fontWeight: 700,
    color: "#1d4ed8",
    backgroundColor: "#dbeafe",
    padding: "3px 8px",
    borderRadius: "999px",
  },
  vsTagGreen: {
    alignSelf: "flex-start",
    fontSize: "11px",
    fontWeight: 700,
    color: "#15803d",
    backgroundColor: "#dcfce7",
    padding: "3px 8px",
    borderRadius: "999px",
  },
  vsTagAmber: {
    alignSelf: "flex-start",
    fontSize: "11px",
    fontWeight: 700,
    color: "#92400e",
    backgroundColor: "#fef3c7",
    padding: "3px 8px",
    borderRadius: "999px",
  },
  vsCardTitle: {
    fontSize: "15px",
    lineHeight: 1.4,
    color: "#111827",
  },
  vsCardMeta: {
    fontSize: "12px",
    color: "#4b5563",
    margin: 0,
  },
  vsCardDesc: {
    fontSize: "13px",
    color: "#4b5563",
    lineHeight: 1.5,
    margin: 0,
  },
  vsCardFooter: {
    marginTop: "auto",
    paddingTop: "8px",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
  },
  vsMiniAction: {
    fontSize: "12px",
    fontWeight: 700,
    color: "#1d4ed8",
    backgroundColor: "#eff6ff",
    border: "1px solid #bfdbfe",
    borderRadius: "6px",
    padding: "5px 10px",
    cursor: "pointer",
  },
  vsExtSmall: {
    fontSize: "12px",
    color: "#6b7280",
    textDecoration: "none",
    fontWeight: 600,
  },
  main: {
    maxWidth: "1120px",
    margin: "24px auto",
    padding: "0 20px 48px",
  },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: "16px",
    border: "1px solid #e5e7eb",
    padding: "28px",
    boxShadow: "0 4px 16px rgba(0,0,0,0.03)",
  },
  tagBadge: {
    display: "inline-block",
    fontSize: "12px",
    fontWeight: 700,
    color: "#1d4ed8",
    backgroundColor: "#eff6ff",
    padding: "4px 10px",
    borderRadius: "999px",
    marginBottom: "10px",
  },
  heroDesc: {
    fontSize: "15px",
    lineHeight: 1.65,
    color: "#4b5563",
    margin: "8px 0 20px",
  },
  primaryBtn: {
    backgroundColor: "#1d4ed8",
    color: "#ffffff",
    border: "none",
    borderRadius: "10px",
    padding: "10px 16px",
    fontSize: "14px",
    fontWeight: 600,
    cursor: "pointer",
  },
  secondaryBtn: {
    backgroundColor: "#f3f4f6",
    color: "#1f2937",
    border: "1px solid #d1d5db",
    borderRadius: "10px",
    padding: "10px 16px",
    fontSize: "14px",
    fontWeight: 600,
    cursor: "pointer",
  },
  subHeading: {
    fontSize: "17px",
    fontWeight: 700,
    margin: "0 0 8px",
  },
  pageTitle: {
    fontSize: "26px",
    fontWeight: 800,
    margin: "0",
  },
  exploreHeader: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: "12px",
    flexWrap: "wrap",
    marginBottom: "18px",
  },
  subTabRow: {
    display: "flex",
    gap: "8px",
    flexWrap: "wrap",
    marginBottom: "14px",
  },
  subTabBtn: {
    padding: "8px 14px",
    borderRadius: "8px",
    border: "1px solid #d1d5db",
    backgroundColor: "#ffffff",
    fontSize: "13px",
    fontWeight: 600,
    color: "#374151",
    cursor: "pointer",
  },
  subTabBtnActive: {
    backgroundColor: "#111827",
    color: "#ffffff",
    borderColor: "#111827",
  },
  filterBtnRow: {
    display: "flex",
    gap: "8px",
    flexWrap: "wrap",
    padding: "12px",
    backgroundColor: "#f9fafb",
    borderRadius: "12px",
    marginBottom: "20px",
  },
  filterChip: {
    padding: "6px 12px",
    borderRadius: "999px",
    border: "1px solid #e5e7eb",
    backgroundColor: "#ffffff",
    fontSize: "12px",
    fontWeight: 600,
    color: "#4b5563",
    cursor: "pointer",
  },
  filterChipActive: {
    backgroundColor: "#dbeafe",
    color: "#1e40af",
    borderColor: "#93c5fd",
  },
  spotGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))",
    gap: "16px",
  },
  myProfileGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
    gap: "14px",
    marginBottom: "24px",
  },
  mySpotSection: {
    paddingTop: "20px",
    borderTop: "1px solid #e5e7eb",
  },
  selectedChipsWrap: {
    display: "flex",
    flexWrap: "wrap",
    gap: "8px",
  },
  selectedSpotTag: {
    fontSize: "13px",
    fontWeight: 600,
    backgroundColor: "#dbeafe",
    color: "#1e3a8a",
    padding: "6px 12px",
    borderRadius: "999px",
  },
  spotCard: {
    border: "1px solid #e5e7eb",
    borderRadius: "12px",
    padding: "14px",
    backgroundColor: "#ffffff",
    display: "flex",
    flexDirection: "column",
    gap: "8px",
  },
  spotTopRow: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: "8px",
  },
  spotName: {
    fontSize: "16px",
  },
  districtText: {
    fontSize: "12px",
    color: "#6b7280",
  },
  levelBadge: {
    fontSize: "11px",
    fontWeight: 700,
    padding: "3px 8px",
    borderRadius: "999px",
    whiteSpace: "nowrap",
  },
  spotMeta: {
    fontSize: "12px",
    color: "#6b7280",
    margin: 0,
  },
  spotDetailLine: {
    fontSize: "12px",
    color: "#374151",
    margin: 0,
  },
  spotSummary: {
    fontSize: "13px",
    color: "#4b5563",
    lineHeight: 1.5,
    margin: 0,
  },
  smallActionBtn: {
    marginTop: "auto",
    padding: "7px 10px",
    borderRadius: "8px",
    border: "1px solid #2563eb",
    backgroundColor: "#ffffff",
    color: "#2563eb",
    fontSize: "12px",
    fontWeight: 700,
    cursor: "pointer",
  },
  smallActionBtnSelected: {
    backgroundColor: "#2563eb",
    color: "#ffffff",
  },
  emptyBox: {
    gridColumn: "1 / -1",
    padding: "32px",
    textAlign: "center",
    color: "#6b7280",
    backgroundColor: "#f9fafb",
    borderRadius: "12px",
  },
  statBox: {
    border: "1px solid #e5e7eb",
    borderRadius: "12px",
    padding: "18px",
    backgroundColor: "#f9fafb",
  },
  statLabel: {
    fontSize: "12px",
    color: "#6b7280",
    fontWeight: 600,
  },
  statValue: {
    fontSize: "20px",
    fontWeight: 800,
    margin: "6px 0",
    color: "#111827",
  },
  chartCard: {
    border: "1px solid #e5e7eb",
    borderRadius: "12px",
    padding: "18px",
    marginBottom: "20px",
    backgroundColor: "#fafafa",
  },
  barRow: {
    display: "grid",
    gridTemplateColumns: "160px 1fr 42px",
    alignItems: "center",
    gap: "12px",
    marginBottom: "10px",
  },
  barLabel: {
    fontSize: "13px",
    fontWeight: 600,
    color: "#374151",
  },
  barTrack: {
    height: "14px",
    backgroundColor: "#e5e7eb",
    borderRadius: "999px",
    overflow: "hidden",
  },
  barFill: {
    height: "100%",
    borderRadius: "999px",
  },
  barNum: {
    fontSize: "13px",
    fontWeight: 700,
    textAlign: "right",
  },
  codeCard: {
    border: "1px solid #1f2937",
    borderRadius: "12px",
    overflow: "hidden",
    backgroundColor: "#0f172a",
  },
  codeHeader: {
    padding: "10px 14px",
    backgroundColor: "#1e293b",
    color: "#f8fafc",
    fontSize: "13px",
    display: "flex",
    justifyContent: "space-between",
  },
  codeHint: {
    fontSize: "12px",
    color: "#93c5fd",
  },
  preBlock: {
    margin: 0,
    padding: "16px",
    color: "#e2e8f0",
    fontSize: "12px",
    lineHeight: 1.55,
    overflowX: "auto",
  },
  extLinkGroup: {
    display: "flex",
    gap: "8px",
    flexWrap: "wrap",
  },
  extLink: {
    fontSize: "12px",
    fontWeight: 600,
    color: "#1d4ed8",
    backgroundColor: "#eff6ff",
    padding: "7px 12px",
    borderRadius: "8px",
    textDecoration: "none",
  },
  mapLayout: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
    gap: "20px",
    alignItems: "start",
  },
  leafletContainer: {
    width: "100%",
    height: "430px",
    borderRadius: "14px",
    border: "1px solid #cbd5e1",
    overflow: "hidden",
    zIndex: 1,
  },
  mapFallbackBox: {
    height: "430px",
    borderRadius: "14px",
    border: "1px solid #cbd5e1",
    backgroundColor: "#f8fafc",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    padding: "20px",
    color: "#475569",
    fontSize: "14px",
  },
  mapSidePanel: {
    border: "1px solid #e5e7eb",
    borderRadius: "12px",
    padding: "16px",
    backgroundColor: "#f9fafb",
  },
  selectedSpotBox: {
    backgroundColor: "#ffffff",
    border: "1px solid #e5e7eb",
    borderRadius: "10px",
    padding: "14px",
    display: "flex",
    flexDirection: "column",
    gap: "8px",
  },
  miniSpotList: {
    display: "flex",
    flexWrap: "wrap",
    gap: "6px",
    marginTop: "6px",
  },
  miniSpotBtn: {
    fontSize: "12px",
    padding: "5px 10px",
    borderRadius: "8px",
    border: "1px solid #d1d5db",
    backgroundColor: "#ffffff",
    cursor: "pointer",
  },
  miniSpotBtnActive: {
    backgroundColor: "#111827",
    color: "#ffffff",
    borderColor: "#111827",
  },
  curationPickGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))",
    gap: "12px",
    marginBottom: "22px",
  },
  curationPickCard: {
    textAlign: "left",
    padding: "14px",
    borderRadius: "12px",
    border: "1px solid #d1d5db",
    backgroundColor: "#ffffff",
    cursor: "pointer",
    display: "flex",
    flexDirection: "column",
    gap: "6px",
  },
  curationPickCardActive: {
    borderColor: "#1d4ed8",
    backgroundColor: "#eff6ff",
  },
  selectPill: {
    fontSize: "11px",
    fontWeight: 700,
    padding: "2px 8px",
    borderRadius: "999px",
    backgroundColor: "#e5e7eb",
    color: "#374151",
  },
  routeResultBox: {
    border: "1px solid #e5e7eb",
    borderRadius: "12px",
    padding: "18px",
    backgroundColor: "#f9fafb",
  },
  routeSummaryBanner: {
    padding: "10px 14px",
    backgroundColor: "#dbeafe",
    color: "#1e3a8a",
    borderRadius: "8px",
    fontSize: "14px",
    marginBottom: "14px",
  },
  routeTimeline: {
    listStyle: "none",
    padding: 0,
    margin: 0,
    display: "flex",
    flexDirection: "column",
    gap: "10px",
  },
  routeStepItem: {
    display: "flex",
    alignItems: "center",
    gap: "12px",
    backgroundColor: "#ffffff",
    border: "1px solid #e5e7eb",
    borderRadius: "10px",
    padding: "12px",
  },
  routeStepBadge: {
    backgroundColor: "#111827",
    color: "#ffffff",
    fontSize: "12px",
    fontWeight: 700,
    padding: "5px 10px",
    borderRadius: "8px",
    whiteSpace: "nowrap",
  },
  moveNote: {
    fontSize: "12px",
    color: "#2563eb",
    marginTop: "3px",
    fontWeight: 600,
  },
  warnText: {
    color: "#b45309",
    fontSize: "14px",
    margin: 0,
  },
  modalBackdrop: {
    position: "fixed",
    inset: 0,
    backgroundColor: "rgba(15, 23, 42, 0.5)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    zIndex: 2000,
    padding: "16px",
  },
  modalCard: {
    width: "100%",
    maxWidth: "380px",
    backgroundColor: "#ffffff",
    borderRadius: "14px",
    padding: "22px",
    boxShadow: "0 20px 40px rgba(0,0,0,0.2)",
  },
  modalForm: {
    display: "flex",
    flexDirection: "column",
    gap: "12px",
    marginTop: "12px",
  },
  inputLabel: {
    display: "flex",
    flexDirection: "column",
    gap: "6px",
    fontSize: "13px",
    fontWeight: 600,
  },
  textInput: {
    padding: "9px 12px",
    borderRadius: "8px",
    border: "1px solid #d1d5db",
    fontSize: "14px",
  },
  modalActions: {
    display: "flex",
    justifyContent: "flex-end",
    gap: "8px",
    marginTop: "6px",
  },
};
