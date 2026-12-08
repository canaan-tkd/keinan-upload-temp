# keinan-upload-temp
Temporary video hosting for Buffer uploads

## 인스타 릴스 자동 게시 (ig/)
- `ig/schedule.json` : 인스타 예약표. Claude가 항목을 넣고, 게시 결과(published·permalink·error)가 여기에 기록된다.
- `.github/workflows/ig-publish.yml` : 30분마다(매시 7분·37분) 게시 시간이 된 릴스를 올린다.
- `.github/workflows/ig-token-refresh.yml` : 매주 월요일 새벽 인스타 토큰을 갱신한다.
- 필요한 Secrets: `IG_TOKEN_ADULT`(taekwon_fight), `IG_TOKEN_KIDS`(canaan_tkd_kids), `IG_TOKEN_COMBAT`(canaan_tkd_combat), `GH_PAT`(Secrets 쓰기 권한).
- 안전장치: 토큰의 계정 이름이 다르면 게시 안 함 / 12시간 넘게 밀린 예약은 올리지 않고 `overdue_hold` / 한 번에 최대 3개.
- 영상 파일은 유튜브·구글(Buffer)도 같은 파일을 쓰므로 이 프로그램은 지우지 않는다. 모든 채널이 끝나면 Claude가 지운다.
