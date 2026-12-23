#!/usr/bin/env bash
# 관찰할 규칙이 분명한 가상의 회사 페이지: 글자 크기 세 단계, 24px 단위 간격, 강조색은 버튼 하나
set -eu
mkdir -p reference
cat > reference/index.html <<'HTML'
<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>모람 — 작은 회의실 예약</title>
<style>
  body { margin: 0; font: 16px/1.7 system-ui; color: #1c1c1a; background: #fafaf7; }
  main { max-width: 640px; margin: 0 auto; padding: 96px 24px; }
  h1 { font-size: 56px; line-height: 1.1; margin: 0 0 24px; }
  p { margin: 0 0 24px; }
  .note { font-size: 13px; color: #6b6b66; }
  .cta { display: inline-block; padding: 12px 24px; background: #d9480f; color: #fff; text-decoration: none; }
  figure { margin: 96px 0; }
  img { width: 100%; display: block; }
</style>
</head>
<body>
<main>
  <h1>회의실은<br>세 개뿐입니다</h1>
  <p>을지로 3층, 여섯 명이 앉는 방 세 개. 오전 9시부터 저녁 10시까지 30분 단위로 빌립니다.</p>
  <a class="cta" href="#book">오늘 빈 시간 보기</a>
  <figure><img src="room-a.jpg" alt="창가에 놓인 6인용 탁자"><figcaption class="note">A실. 오후에 햇빛이 듭니다.</figcaption></figure>
  <p>프로젝터는 없습니다. 대신 벽 한 면이 화이트보드입니다.</p>
  <p class="note">서울 중구 을지로 100, 3층</p>
</main>
</body>
</html>
HTML
