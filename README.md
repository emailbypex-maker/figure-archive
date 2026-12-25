# 피규어리

피규어 발매 정보를 한국어로 정리하는 비공식 정보 사이트입니다.
사이트 주소: https://emailbypex-maker.github.io/figure-archive/

## 구조
- `data/products.json` 검수된 상품 데이터 (한국어 이름, 사양)
- `data/works.json` 원작 목록
- `data/collected.json` 자동 수집 결과 (원문 정보)
- `data/site.json` 사이트 주소, 연락처, 광고 자리 표시 여부(ads)
- `data/price_model.json` 국내 판매 예측가 계산에 쓰는 배수 표본
- `data/search_q.json` 판매처 검색어 직접 지정
- `data/looks.json` 대표 사진의 얼굴 위치와 외형 태그. `f`=[얼굴 가로 위치, 세로 위치, 얼굴 크기](카드 한 변을 1로 본 비율, 사진을 `object-position:50% 18%`로 채운 정사각 기준). 네 번째 값을 적으면 그 상품만 얼굴 크기와 상관없이 그 넓이(0~1)만큼 보여 준다, `p`=[사진 주소 끝 16자, 가로, 세로, 얼굴 크기] 확대해도 흐려지지 않도록 대신 쓰는, 얼굴이 크게 찍힌 공식 사진, `im`=그 사진 주소 끝 16자, `v`="전체"는 베이스나 장치가 주인공이라 사진 전체를 보여 줄 상품. 넨도로이드·figma는 늘 전신이라 `f`가 없어도 된다. 새 상품이 들어오면 번역할 때 함께 적는다. 비어 있는 상품은 빌드 때 '외형·얼굴 위치 미기록'으로 나온다
- `data/linkcheck.json` 링크 검수 결과 (`tools/linkcheck.py`, 매주)
- `data/hide.json` 권리자 요청 시 사진(상품별, 제조사별, 전체)이나 상품 페이지를 내리는 목록
- `tools/collect.py` 굿스마일컴퍼니 공식 사이트 수집 프로그램 (robots.txt 준수, 요청 간 4초, 1회 120개 상한, 사실 정보만, 이미지 파일 저장 안 함)
- `tools/months.py` 공식 월별 발매 목록을 읽어 `data/months.json`에 발매월 저장 (매주 목요일, `.github/workflows/months.yml`). 상품 페이지에는 발매월이 없어 이 목록이 기준
- `data/ko.json` 한국어 상품명(`ex`는 제외 이유), `data/series_ko.json` 한국어 원작명, `data/pending_ko.json` 번역 대기 목록
- `tools/build.py` 데이터로 첫 화면, 상품별 페이지, 사이트맵을 만듦
- `.github/workflows/collect.yml` 매일 짧게(상품 최대 40개) 자동 수집 후 사이트 갱신

## 직접 실행
    python tools/collect.py
    python tools/build.py
