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
- `data/looks.json` 대표 사진의 얼굴 위치와 외형 태그. `f`=[얼굴 가로 위치, 세로 위치, 얼굴 크기](카드 한 변을 1로 본 비율, 사진을 `object-position:50% 18%`로 채운 정사각 기준). 네 번째 값을 적으면 그 상품만 얼굴 크기와 상관없이 그 넓이(0~1)만큼 보여 준다, `p`=[사진 주소 끝 16자, 가로, 세로, 얼굴 크기] 확대해도 흐려지지 않도록 대신 쓰는, 얼굴이 크게 찍힌 공식 사진, `im`=그 사진 주소 끝 16자, `v`="전체"는 베이스나 장치가 주인공이라 사진 전체를 보여 줄 상품. 넨도로이드·figma는 늘 전신이라 `f`가 없어도 된다. 외형 값은 다음 말로만 적는다: `face`(얼굴상) 고양이상·강아지상·여우상·늑대상·토끼상·사슴상, `len`(머리 길이) 숏컷·단발·중단발·장발·초장발, `sty`(헤어스타일, 여러 개) 생머리·웨이브·레이어드·양갈래·포니테일·사이드테일·땋은 머리·올림머리·반묶음, `body`(체형) 아담형·보통형·장신형·근육형·SD형·마스코트형, `pose`(자세) 서기·앉기·눕기·움직이기, `ft`(신체 특징과 소품, 여러 개) 동물 귀·꼬리·뿔·날개·헤일로·무기·총기·악기·모자·안경(총은 총기, 칼·지팡이·방패 등은 무기), `fit`(의상) 일상복·교복·정장·제복·드레스·메이드복·무대의상·전통의상·판타지의상·전투복·바디슈트·운동복·수영복. 새 상품이 들어오면 번역할 때 함께 적는다. 비어 있는 상품은 빌드 때 '외형·얼굴 위치 미기록'으로 나온다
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
- 다이어리(`#diary`)는 서버 없이 브라우저 `localStorage`의 `fa_diary`에만 저장한다. 형식은 `templates/index.html`의 '다이어리' 주석 참고. 형식을 바꿀 때는 `dyOk`가 예전 기록도 읽을 수 있어야 한다. `#diary-상품id`로 열면 그 상품이 채워진다. 공개 리뷰는 관리 수단과 서버가 없어 넣지 않았다
