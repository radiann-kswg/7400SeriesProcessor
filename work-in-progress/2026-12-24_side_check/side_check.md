# side_check.py の出力（同居なしの形。2026-12-24。机上・審査待ち）

D152 の違反が新しく出る組 344（故障 66 種。つながったかたまり 1 つ）。2 つとも単独では気づけない組 209
- A の側 38 種（単独では気づけない 29 種）: U1.1=H、U2.1=H、U2.2=H〔気づける〕、U2.5=H〔気づける〕、U2 の出力が全部 H〔気づける〕、U4.2=H、U4.4=H、U4.6=H、U4.8=H、U4.11=H、U4.12=H、U4.13=H、U6.11=L、U6.12=L、U6 の出力が全部 L〔気づける〕、U7.5=H、U7.6=H〔気づける〕、U7.8=H〔気づける〕、U7.9=H〔気づける〕、U7 の出力が全部 H〔気づける〕、RX.2=L、RX.3=H、RX.4=H、RX.6=L、RX.8=H、RX.9=L、RX の出力が全部 H、X1.1=H、X1.3=H、X1.6=H、X1.12=H、X1.13=H、X1 の出力が全部 H〔気づける〕、W3.9=H、W3.13=H、W3 の出力が全部 H、RC が働かない、スイッチ shortA
- B の側 28 種（単独では気づけない 17 種）: X2.11=L〔気づける〕、X2.12=L、X2 の出力が全部 L〔気づける〕、Y1.2=L〔気づける〕、Y1.4=H、Y1.5=L〔気づける〕、Y1 の出力が全部 L〔気づける〕、Y2.1=H〔気づける〕、Y2.3=L〔気づける〕、Y2 の出力が全部 L〔気づける〕、G1.1=H、G1.2=H、G1.3=H、G1.8=H、G1.9=H、G1.10=H、G1.12=H、G1.13=H、G2.2=H、G2.3=L、G2.4=L〔気づける〕、G2.6=H〔気づける〕、G2.8=H、G2.9=L、G2.11=L、G2.12=H、G2 の出力が全部 H〔気づける〕、2 本目の RC low

見る線 83 本（IC の足につながる線 79 本と、RC の模型の線 4 本）。場面は正常な 1 語と 675 場面

|側|故障（単独では気づけない）|正常な 1 語で違う線|675 場面のどれかで違う線|違う場面の数|違う場面の種類|
|---|---|---|---|---:|---|
|A|U1.1=H|TOKEN|ACCEPT、ACK、BAD、CAUGHT_n、DA、EXPA_n、GO、KEEP、LBUF_n、NEXT、PASS_n、PASTA_n、PULSE、S1、S2、S3、S4、SEEN、SENSE、SLOTA、TOKEN、UNUSED、USED、WA_n、WE_n、WR_n、WS_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|U2.1=H|MON、NEXT、PASS_n、PULSE、S1、S2、S3、S4、WA_n|DA、FAIL_D、LATE、LONG、MON、NEXT、ON_TIME、PASS_n、PULSE、S1、S2、S3、S4、SAFE_B、UNUSED、USED、WA_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|U4.2=H|無い|DA、EXPA_n、LIVE、NEXT、PASTA_n、S1、S2、S3、S4、SAFE、UNUSED、USED|45|停止信号と初期化|
|A|U4.4=H|無い|ACCEPT、ACK、BAD、DA、EXPA_n、GO、KEEP、LBUF_n、NEXT、PASS_n、PASTA_n、PULSE、S1、S2、S3、S4、SLOTA、UNUSED、USED、WA_n|435|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|U4.6=H|KEEP、TOKEN|ACCEPT、ACK、BAD、CAUGHT_n、DA、EXPA_n、GO、KEEP、LBUF_n、NEXT、PASS_n、PASTA_n、PULSE、S1、S2、S3、S4、SEEN、SENSE、SLOTA、TOKEN、UNUSED、USED、WA_n、WE_n、WR_n、WS_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|U4.8=H|ARM、HOLD|ACCEPT、ACK、ARM、BAD、DA、EXPA_n、GO、HOLD、KEEP、LBUF_n、NEXT、PASS_n、PASTA_n、PULSE、S1、S2、S3、S4、SLOTA、TOKEN、UNUSED、USED、WA_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|U4.11=H|ARM、HOLD|ACCEPT、ACK、ARM、BAD、DA、EXPA_n、GO、HOLD、KEEP、LBUF_n、NEXT、PASS_n、PASTA_n、PULSE、S1、S2、S3、S4、SLOTA、TOKEN、UNUSED、USED、WA_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|U4.12=H|NEXT、SAFE、UNUSED、USED|ACCEPT、ACK、BAD、CAUGHT_n、DA、EXPA_n、GO、KEEP、LBUF_n、LIVE、NEXT、PASS_n、PASTA_n、PULSE、S1、S2、S3、S4、SAFE、SEEN、SENSE、SLOTA、UNUSED、USED、WA_n、WE_n、WR_n、WS_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|U4.13=H|無い|ACCEPT、ACK、BAD、CAUGHT_n、DA、EXPA_n、GO、KEEP、LBUF_n、LIVE、NEXT、PASS_n、PASTA_n、PULSE、S1、S2、S3、S4、SAFE、SEEN、SENSE、SLOTA、UNUSED、USED、WA_n、WE_n、WR_n、WS_n|45|停止信号と初期化|
|A|U6.11=L|DRIVE|CUT、DA、DRIVE、FAIL_D、HOLD、HOT、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、TRIP_n、UNUSED、USED|363|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|U6.12=L|DRIVE|CUT、DA、DRIVE、FAIL_D、HOLD、HOT、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、TRIP_n、UNUSED、USED|363|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|U7.5=H|無い|ACCEPT、DA、GO、NEXT、PULSE、S1、S2、S3、S4、UNUSED、USED、WA_n|272|停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|RX.2=L|無い|CUT、DA、FAIL_D、HOLD、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、TRIP_n、UNUSED、USED|9|TICKの停止、両方の停止、離脱と停止|
|A|RX.3=H|無い|CUT、DA、FAIL_D、HOLD、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、TRIP_n、UNUSED、USED|9|TICKの停止、両方の停止、離脱と停止|
|A|RX.4=H|無い|CUT、DA、FAIL_D、HOLD、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、UNUSED、USED|9|TICKの停止、両方の停止、離脱と停止|
|A|RX.6=L|CUT、RC_OK、READY|CUT、DA、FAIL_D、HOLD、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、UNUSED、USED|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|RX.8=H|RC_OK、READY|DA、FAIL_D、HOLD、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、UNUSED、USED|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|RX.9=L|RC_OK、READY|DA、FAIL_D、HOLD、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、UNUSED、USED|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|RX の出力が全部 H|CUT、RC_OK、READY|CUT、DA、FAIL_D、HOLD、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、TRIP_n、UNUSED、USED|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|X1.1=H|無い|DA、LIVE、NEXT、S1、S2、S3、S4、UNUSED、USED|90|停止信号と初期化|
|A|X1.3=H|無い|ACCEPT、ACK、ARM、BAD、DA、EXPA_n、GO、HOLD、KEEP、LBUF_n、LOG_OK、NEXT、PASS_n、PASTA_n、PULSE、S1、S2、S3、S4、SLOTA、TOKEN、UNUSED、USED、WA_n|333|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|X1.6=H|ARM、HOLD、LOG_OK|ACCEPT、ACK、ARM、BAD、DA、EXPA_n、GO、HOLD、KEEP、LBUF_n、LOG_OK、NEXT、PASS_n、PASTA_n、PULSE、S1、S2、S3、S4、SLOTA、TOKEN、UNUSED、USED、WA_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|X1.12=H|LIVE、MON、NEXT、PASS_n、PULSE、S1、S2、S3、S4、WA_n|DA、FAIL_D、LATE、LIVE、LONG、MON、NEXT、ON_TIME、PASS_n、PULSE、S1、S2、S3、S4、SAFE_B、UNUSED、USED、WA_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|X1.13=H|無い|DA、FAIL_D、LATE、LIVE、LONG、NEXT、ON_TIME、S1、S2、S3、S4、SAFE_B、UNUSED、USED|144|TICKの停止、両方の停止、離脱と停止、電源|
|B|X2.12=L|FB、FD_n、nFBW|DONE_n、DRIVE、FB、FD_n、OPEN、OPEN_CLK、OPEN_n、SELH、SEL_n、nFBW|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|W3.9=H|RC_OK|DA、FAIL_D、LATE、LIVE、LONG、NEXT、ON_TIME、RC_OK、S1、S2、S3、S4、SAFE_B、UNUSED、USED|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|W3.13=H|RC_OK|DA、FAIL_D、LATE、LIVE、LONG、NEXT、ON_TIME、RC_OK、S1、S2、S3、S4、SAFE_B、UNUSED、USED|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|W3 の出力が全部 H|FAIL_D、LATE、RC_OK|DA、FAIL_D、LATE、LIVE、LONG、NEXT、RC_OK、S1、S2、S3、S4、UNUSED、USED|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|B|Y1.4=H|DRIVE、OPEN、OPEN_CLK、OPEN_n、SELH、SEL_n|DRIVE、HOT、OPEN、OPEN_CLK、OPEN_n、SELH、SEL_n、TRIP_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|B|G1.1=H|無い|EXPB_n、PASTB_n、SAFE2、SAFE_B|45|停止信号と初期化|
|B|G1.2=H|無い|CAUGHT_n、DONE_n、DRIVE、EXPB_n、FB、FD_n、KEEP2、OPEN、OPEN_CLK、OPEN_n、PASTB_n、SAFE2、SAFE_B、SEEN、SELH、SEL_n、SENSE、SLOTB、SLOTB_n、WE_n、WR_n、WS_n、nFB、nFBW|45|停止信号と初期化|
|B|G1.3=H|無い|DONE_n、DRIVE、EXPB_n、FB、FD_n、KEEP2、OPEN、OPEN_CLK、OPEN_n、PASS2、PASTB_n、SELH、SEL_n、SLOTB、SLOTB_n、nFB、nFBW|462|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|B|G1.8=H|DRIVE、OPEN、OPEN_CLK、OPEN_n、SAFE_B、SELH、SEL_n|DRIVE、HOT、OPEN、OPEN_CLK、OPEN_n、SAFE_B、SELH、SEL_n、TRIP_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|B|G1.9=H|DRIVE、OPEN、OPEN_CLK、OPEN_n、SAFE_B、SELH、SEL_n|DRIVE、HOT、OPEN、OPEN_CLK、OPEN_n、SAFE_B、SELH、SEL_n、TRIP_n|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|B|G1.10=H|無い|SAFE_B|9|TICKの停止、両方の停止、離脱と停止|
|B|G1.12=H|DRIVE、OPEN、OPEN_CLK、OPEN_n、SAFE2、SAFE_B、SELH、SEL_n|CAUGHT_n、DONE_n、DRIVE、EXPB_n、FB、FD_n、HOT、KEEP2、OPEN、OPEN_CLK、OPEN_n、PASTB_n、SAFE2、SAFE_B、SEEN、SELH、SEL_n、SENSE、SLOTB、SLOTB_n、TRIP_n、WE_n、WR_n、WS_n、nFB、nFBW|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|B|G1.13=H|無い|EXPB_n、HOT、PASTB_n、SAFE2、SAFE_B、TRIP_n|360|電源、電源と停止|
|B|G2.2=H|無い|DONE_n、DRIVE、FB、FD_n、OPEN、OPEN_CLK、OPEN_n、SELH、SEL_n、nFB、nFBW|652|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|B|G2.3=L|FB、FD_n、nFB、nFBW|DONE_n、DRIVE、FB、FD_n、OPEN、OPEN_CLK、OPEN_n、SELH、SEL_n、nFB、nFBW|675|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|B|G2.8=H|無い|SAFE_B、TRIP2_n|9|TICKの停止、両方の停止、離脱と停止|
|B|G2.9=L|無い|SAFE_B、TRIP2_n|9|TICKの停止、両方の停止、離脱と停止|
|B|G2.11=L|SENSE|HOT2、SAFE_B、SENSE、TRIP2_n|363|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|B|G2.12=H|SENSE|HOT2、SAFE_B、SENSE、TRIP2_n|363|TICKの停止、両方の停止、停止信号と初期化、離脱、離脱と停止、電源、電源と停止|
|A|RC が働かない|無い|CUT、DA、FAIL_D、HOLD、HOT、KEEP、KEEP2、LATE、LIVE、LOG_OK、LONG、NEXT、ON_TIME、PASS_n、RC_OK、READY、S1、S2、S3、S4、SAFE_B、TRIP_n、UNUSED、USED|9|TICKの停止、両方の停止、離脱と停止|
|B|2 本目の RC low|無い|HOT2、SAFE_B、TRIP2_n|9|TICKの停止、両方の停止、離脱と停止|
|A|スイッチ shortA|無い|無い|0|—|

- 正常な 1 語だけ: 違いが出る故障 25／46 種。線を欲張りに選ぶと 7 本: RC_OK（7 種）、DRIVE（6 種）、HOLD（3 種）、NEXT（3 種）、TOKEN（2 種）、nFBW（2 種）、SENSE（2 種）。どの線にも出ない: U4.2=H（A）、U4.4=H（A）、U4.13=H（A）、U7.5=H（A）、RX.2=L（A）、RX.3=H（A）、RX.4=H（A）、X1.1=H（A）、X1.3=H（A）、X1.13=H（A）、G1.1=H（B）、G1.2=H（B）、G1.3=H（B）、G1.10=H（B）、G1.13=H（B）、G2.2=H（B）、G2.8=H（B）、G2.9=L（B）、RC が働かない（A）、2 本目の RC low（B）、スイッチ shortA（A）

- 675 場面のどれか: 違いが出る故障 45／46 種。線を欲張りに選ぶと 3 本: USED（28 種）、SAFE_B（12 種）、DRIVE（5 種）。どの線にも出ない: スイッチ shortA（A）

- 時計が止まる場面（TICKの停止・両方の停止）だけ: 違いが出る故障 38／46 種。線を欲張りに選ぶと 8 本: SAFE_B（24 種）、PASS_n（6 種）、USED（2 種）、nFBW（2 種）、KEEP（1 種）、DRIVE（1 種）、KEEP2（1 種）、nFB（1 種）。どの線にも出ない: U4.2=H（A）、U4.13=H（A）、U7.5=H（A）、X1.1=H（A）、G1.1=H（B）、G1.2=H（B）、G1.13=H（B）、スイッチ shortA（A）

|A の線・B の線|故障なしで動きが違う場面（正常な 1 語／675 場面）|気づけない故障のうち、故障なしで同じ動きの場面で対がずれるもの（A の側／B の側）|
|---|---|---|
|TOKEN・PASS2|同じ／0|6／1|
|SLOTA・SLOTB|同じ／0|9／3|
|PASTA_n・PASTB_n|同じ／0|10／5|
|FSEENA・FSEENB|同じ／0|0／0|
|T2A_n・T2B_n|同じ／0|0／0|
|EXPA_n・EXPB_n|同じ／0|10／5|
|HOT・HOT2|同じ／0|3／8|
|TRIP_n・TRIP2_n|同じ／0|6／10|
|SAFE・SAFE2|同じ／0|3／4|
|KEEP・KEEP2|同じ／102|18／3|
|DRIVE・SENSE|同じ／0|6／11|
|PULSE・OPEN|同じ／0|12／9|

故障なしで SRAM に届く書込みが 1 度も出ない場面 312／676

- 書く場面も使う: 45／46 種が 4 場面で見える。見えない: スイッチ shortA（A）
  - 離脱と停止 {"cut":7,"half":1,"event":[{"LINK":0},{"LINK":1}],"stop":"both"}: 38 種（見る線 USED・SAFE_B・EXPA_n・nFBW・DRIVE・KEEP2・nFB）: U1.1=H、U2.1=H、U4.4=H、U4.6=H、U4.8=H、U4.11=H、U4.12=H、U6.11=L、U6.12=L、RX.2=L、RX.3=H、RX.4=H、RX.6=L、RX.8=H、RX.9=L、RX の出力が全部 H、X1.3=H、X1.6=H、X1.12=H、X1.13=H、X2.12=L、W3.9=H、W3.13=H、W3 の出力が全部 H、Y1.4=H、G1.3=H、G1.8=H、G1.9=H、G1.10=H、G1.12=H、G2.2=H、G2.3=L、G2.8=H、G2.9=L、G2.11=L、G2.12=H、RC が働かない、2 本目の RC low
  - 停止信号と初期化 {"cut":0,"half":0,"event":[{"STOP":0},{},{"STOP":1}]}: 4 種（見る線 LIVE・PULSE・SAFE2）: U4.2=H、U7.5=H、X1.1=H、G1.1=H
  - 停止信号と初期化 {"cut":0,"half":0,"event":[{"INIT_n":0},{},{"INIT_n":1}]}: 2 種（見る線 SAFE・SAFE2）: U4.13=H、G1.2=H
  - 電源 {"cut":0,"half":0,"event":[{"A":0},{},{"A":1}]}: 1 種（見る線 SAFE2）: G1.13=H

- 書かない場面だけ: 33／46 種が 3 場面で見える。見えない: U6.11=L（A）、U6.12=L（A）、RX.2=L（A）、RX.3=H（A）、RX.4=H（A）、G1.10=H（B）、G2.8=H（B）、G2.9=L（B）、G2.11=L（B）、G2.12=H（B）、RC が働かない（A）、2 本目の RC low（B）、スイッチ shortA（A）
  - 停止信号と初期化 {"cut":0,"half":0,"event":[{"STOP":0},{},{"STOP":1}]}: 29 種（見る線 NEXT・DRIVE・RC_OK・TOKEN・LIVE・KEEP・SAFE2）: U1.1=H、U2.1=H、U4.2=H、U4.4=H、U4.6=H、U4.8=H、U4.11=H、U4.12=H、U7.5=H、RX.6=L、RX.8=H、RX.9=L、RX の出力が全部 H、X1.1=H、X1.3=H、X1.6=H、X1.12=H、X2.12=L、W3.9=H、W3.13=H、W3 の出力が全部 H、Y1.4=H、G1.1=H、G1.3=H、G1.8=H、G1.9=H、G1.12=H、G2.2=H、G2.3=L
  - 電源 {"cut":0,"half":0,"event":[{"A":0},{},{"A":1}]}: 2 種（見る線 LIVE・SAFE2）: X1.13=H、G1.13=H
  - 停止信号と初期化 {"cut":2,"half":0,"event":[{"INIT_n":0},{},{"INIT_n":1}]}: 2 種（見る線 PULSE・DRIVE）: U4.13=H、G1.2=H

- 書く場面も使い、場面の終わりの値だけを見る: 37／46 種が 5 場面で見える。見えない: Y1.4=H（B）、G1.1=H（B）、G1.10=H（B）、G2.8=H（B）、G2.9=L（B）、G2.11=L（B）、G2.12=H（B）、2 本目の RC low（B）、スイッチ shortA（A）
  - TICKの停止 {"cut":7,"half":1,"stop":"tick"}: 23 種（見る線 FAIL_D・HOLD・nFB・KEEP・KEEP2）: U2.1=H、U4.6=H、U4.8=H、U4.11=H、U6.11=L、U6.12=L、RX.2=L、RX.3=H、RX.4=H、RX.6=L、RX.8=H、RX.9=L、RX の出力が全部 H、X1.6=H、X1.12=H、X1.13=H、W3.9=H、W3.13=H、W3 の出力が全部 H、G1.3=H、G2.2=H、G2.3=L、RC が働かない
  - 停止信号と初期化 {"cut":2,"half":0,"event":[{"INIT_n":0},{},{"INIT_n":1}]}: 7 種（見る線 USED・DONE_n）: U1.1=H、U4.12=H、U4.13=H、U7.5=H、X2.12=L、G1.2=H、G1.12=H
  - 電源 {"cut":0,"half":0,"event":[{"A":0}]}: 3 種（見る線 SAFE_B）: G1.8=H、G1.9=H、G1.13=H
  - 停止信号と初期化 {"cut":7,"half":1,"event":[{"STOP":0},{},{"STOP":1}]}: 3 種（見る線 USED・HOLD）: U4.2=H、X1.1=H、X1.3=H
  - 離脱 {"cut":2,"half":0,"event":[{"LINK":0},{"LINK":1}]}: 1 種（見る線 USED）: U4.4=H

- 書かない場面だけで、終わりの値だけを見る: 28／46 種が 4 場面で見える。見えない: U2.1=H（A）、U4.2=H（A）、U6.11=L（A）、U6.12=L（A）、RX.2=L（A）、RX.3=H（A）、RX.4=H（A）、X1.1=H（A）、Y1.4=H（B）、G1.1=H（B）、G1.10=H（B）、G2.8=H（B）、G2.9=L（B）、G2.11=L（B）、G2.12=H（B）、RC が働かない（A）、2 本目の RC low（B）、スイッチ shortA（A）
  - 電源 {"cut":0,"half":0,"event":[{"A":0}]}: 19 種（見る線 RC_OK・SAFE_B・HOLD・nFB・SAFE・KEEP・LIVE）: U4.6=H、U4.8=H、U4.11=H、U4.12=H、RX.6=L、RX.8=H、RX.9=L、RX の出力が全部 H、X1.6=H、X1.12=H、W3.9=H、W3.13=H、W3 の出力が全部 H、G1.8=H、G1.9=H、G1.12=H、G1.13=H、G2.2=H、G2.3=L
  - 離脱 {"cut":2,"half":0,"event":[{"LINK":0},{"LINK":1}]}: 6 種（見る線 USED・DONE_n）: U1.1=H、U4.4=H、U7.5=H、X1.3=H、X2.12=L、G1.3=H
  - 停止信号と初期化 {"cut":2,"half":0,"event":[{"INIT_n":0},{},{"INIT_n":1}]}: 2 種（見る線 USED・DONE_n）: U4.13=H、G1.2=H
  - 電源 {"cut":0,"half":0,"event":[{"A":0},{},{"A":1}]}: 1 種（見る線 LIVE）: X1.13=H

## half_open.py の出力（同じ形）

- スイッチ shortA: PULSE だけが 1 度も出ない故障 106 種。1 語の書込みで WE_n が L になるもの: 故障だけ 0 種、短絡を重ねる 106 種。SRAM に届く WR_n が L になるもの: 短絡を重ねる 106 種
- スイッチ shortB: OPEN だけが 1 度も出ない故障 65 種。1 語の書込みで WE_n が L になるもの: 故障だけ 0 種、短絡を重ねる 65 種。SRAM に届く WR_n が L になるもの: 短絡を重ねる 3 種
