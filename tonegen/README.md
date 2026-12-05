# tonegen: 텍스트로 SoundShed 톤 만들기

원하는 소리를 글로 적으면 Claude(`claude-opus-5-5`)가 Spark 40 이펙트 체인을 골라
SoundShed Tone JSON(또는 Spark 프리셋 JSON)으로 저장해 줍니다.

## 준비

```bash
pip install -r requirements.txt
ant auth login        # 또는 ANTHROPIC_API_KEY 환경변수 설정
```

## 사용법

```bash
python -m tonegen "Tele clean country twang"
python -m tonegen "존 메이어 Slow Dancing 같은 블루지 클린톤" -o mayer.json
python -m tonegen "90s grunge rhythm" --format spark --stdout
```

- `--format tone` (기본): SoundShed `Tone` 형식 (`soundshed-app/src/core/soundshedApi.ts`)
- `--format spark`: Spark 프리셋 형식 (`meta`, `sigpath`), SoundShed의 `FxMappingToneToSpark`와 같은 변환
- `--effort low|medium|high|xhigh|max`: 모델이 얼마나 깊게 고민할지 (기본 medium)

## 동작 방식

1. `fx_catalog.json`: soundshed-app의 `sparkFxCatalog.ts`에서 뽑은 Spark 40 유닛 88개
   (앰프 39, 드라이브 15 등, 원본에서 `isRemoved`인 것은 제외)
2. Claude가 7개 슬롯(gate, comp, drive, amp, modulation, delay, reverb)마다
   카탈로그 안의 유닛과 파라미터 값(0~1)을 고릅니다. 구조화 출력(JSON schema)이라
   카탈로그에 없는 유닛은 고를 수 없습니다.
3. `tone.py`가 빠진 파라미터는 기본값으로 채우고, 범위를 벗어난 값은 0~1로 자르고,
   최종 JSON을 검사합니다. 고친 내용은 "참고:" 줄로 보여 줍니다.

## 확인되지 않은 부분 (추측)

- soundshed-app main 브랜치는 1.5.0이라, 1.7.3에서 포맷이 바뀌었는지는 아직 확인하지 못했어요.
- `version: "0.7"`은 Spark 프리셋에서 흔히 보이는 값을 넣은 추측이에요.
- SoundShed는 톤을 앱 내부 저장소(favourites)에 두기 때문에, 만든 JSON 파일을 앱에
  어떻게 불러올지는 실제 1.7.3 앱에서 확인이 필요해요.

## 테스트

```bash
python -m unittest tests.test_tonegen
```
