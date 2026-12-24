故障 64 種、組 1985。片方の打ち切りが効かない: 1 つ 15 種、2 つ 748 組

|手順|読む場所|1 つ: 効かないのに通る|2 つ: 同じ（判定の固着を除く）|判定の固着との組|点検の間に実効の書込み（1 つ／2 つ）|1 つ: 書けない側の故障で通る|
|---|---|---:|---:|---:|---:|---:|
|引上げ固定（Codex 21:30 の形）|RAW_n と MID_n|1|68|15|0／17|8|
|引上げ固定（Codex 21:30 の形）|上に、SRAM の足の WE_n・SEL_n|1|60|15|0／11|8|
|引上げ固定＋両方を閉じる段|RAW_n と MID_n|1|36|15|1／41|5|
|引上げ固定＋両方を閉じる段|上に、SRAM の足の WE_n・SEL_n|1|27|15|0／13|5|
|行き先を切り替える|RAW_n と MID_n|0|1|15|0／18|3|
|行き先を切り替える|上に、SRAM の足の WE_n・SEL_n|0|1|15|0／11|3|

## 引上げ固定（Codex 21:30 の形）、RAW_n と MID_n

- 効かないのに通る 2 つの組（判定の固着を除く）: PULSE=L ＋ 引上げ=開放、OPEN=L ＋ 引上げ=開放、OPEN=H ＋ RAW=H、OPEN=H ＋ RAW@読元=H、OPEN=H ＋ RAW@読1=H、OPEN=H ＋ MID=H、OPEN=H ＋ MIDの抵抗=短絡、TB=L ＋ 引上げ=開放、TB=H ＋ RAW=H、TB=H ＋ RAW@読元=H、TB=H ＋ RAW@読1=H、TB=H ＋ MID=H、TB=H ＋ MIDの抵抗=短絡、TB@OR=L ＋ 引上げ=開放、TB@OR=H ＋ RAW=H、TB@OR=H ＋ RAW@読元=H、TB@OR=H ＋ RAW@読1=H、TB@OR=H ＋ MID=H、TB@OR=H ＋ MIDの抵抗=短絡、GB=L ＋ 引上げ=開放、GB=H ＋ RAW=H、GB=H ＋ RAW@読元=H、GB=H ＋ RAW@読1=H、GB=H ＋ MID=H、GB=H ＋ MIDの抵抗=短絡、GB@SW=L ＋ 引上げ=開放、GB@SW=H ＋ RAW=H、GB@SW=H ＋ RAW@読元=H、GB@SW=H ＋ RAW@読1=H、GB@SW=H ＋ MID=H、GB@SW=H ＋ MIDの抵抗=短絡、RAW=H ＋ SWB=短絡、RAW@読元=H ＋ SWB=短絡、RAW@読元=H ＋ 引上げ=開放、RAW@読1=H ＋ SWB=短絡、RAW@読1=H ＋ 引上げ=開放、RAW@読2=L ＋ 引上げ=開放、RAW@読2=H ＋ 引上げ=開放、RAW@WE=L ＋ 引上げ=開放、RAW@WE=H ＋ 引上げ=開放、SELraw=L ＋ 引上げ=開放、SELraw=H ＋ 引上げ=開放、禁止=L ＋ 引上げ=開放、禁止=H ＋ 引上げ=開放、禁止@WE=L ＋ 引上げ=開放、禁止@WE=H ＋ 引上げ=開放、禁止@SEL=L ＋ 引上げ=開放、禁止@SEL=H ＋ 引上げ=開放、WE=L ＋ 引上げ=開放、WE=H ＋ 引上げ=開放、WE@SRAM=L ＋ 引上げ=開放、WE@SRAM=H ＋ 引上げ=開放、WE@読=L ＋ 引上げ=開放、WE@読=H ＋ 引上げ=開放、SEL=L ＋ 引上げ=開放、SEL=H ＋ 引上げ=開放、SEL@SRAM=L ＋ 引上げ=開放、SEL@SRAM=H ＋ 引上げ=開放、SEL@読=L ＋ 引上げ=開放、SEL@読=H ＋ 引上げ=開放、SWB=短絡 ＋ MID=H、SWB=短絡 ＋ MIDの抵抗=短絡、SWB=開放 ＋ 引上げ=開放、MID=L ＋ MIDの抵抗=短絡、MID=H ＋ 引上げ=開放、TM=H ＋ 引上げ=開放、引上げ=開放 ＋ MIDの抵抗=開放、引上げ=開放 ＋ MIDの抵抗=短絡
- 書けない側の 1 つの故障で通るもの: PULSE=L、OPEN=L、GB=L、GB@SW=L、RAW=H、SWB=開放、MID=H、MIDの抵抗=短絡
- 点検の間に実効の書込み: 1 つ なし。2 つ OPEN=H ＋ 禁止=L、TB=H ＋ 禁止=L、TB@OR=H ＋ 禁止=L、GB=H ＋ 禁止=L、GB@SW=H ＋ 禁止=L、RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ SWB=短絡、禁止=L ＋ 引上げ=開放、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L

## 引上げ固定（Codex 21:30 の形）、上に、SRAM の足の WE_n・SEL_n

- 効かないのに通る 2 つの組（判定の固着を除く）: PULSE=L ＋ 引上げ=開放、OPEN=L ＋ 引上げ=開放、OPEN=H ＋ RAW=H、OPEN=H ＋ RAW@読元=H、OPEN=H ＋ RAW@読1=H、OPEN=H ＋ MID=H、OPEN=H ＋ MIDの抵抗=短絡、TB=L ＋ 引上げ=開放、TB=H ＋ RAW=H、TB=H ＋ RAW@読元=H、TB=H ＋ RAW@読1=H、TB=H ＋ MID=H、TB=H ＋ MIDの抵抗=短絡、TB@OR=L ＋ 引上げ=開放、TB@OR=H ＋ RAW=H、TB@OR=H ＋ RAW@読元=H、TB@OR=H ＋ RAW@読1=H、TB@OR=H ＋ MID=H、TB@OR=H ＋ MIDの抵抗=短絡、GB=L ＋ 引上げ=開放、GB=H ＋ RAW=H、GB=H ＋ RAW@読元=H、GB=H ＋ RAW@読1=H、GB=H ＋ MID=H、GB=H ＋ MIDの抵抗=短絡、GB@SW=L ＋ 引上げ=開放、GB@SW=H ＋ RAW=H、GB@SW=H ＋ RAW@読元=H、GB@SW=H ＋ RAW@読1=H、GB@SW=H ＋ MID=H、GB@SW=H ＋ MIDの抵抗=短絡、RAW=H ＋ SWB=短絡、RAW@読元=H ＋ SWB=短絡、RAW@読元=H ＋ 引上げ=開放、RAW@読1=H ＋ SWB=短絡、RAW@読1=H ＋ 引上げ=開放、RAW@読2=L ＋ 引上げ=開放、RAW@読2=H ＋ 引上げ=開放、RAW@WE=L ＋ 引上げ=開放、RAW@WE=H ＋ 引上げ=開放、SELraw=L ＋ 引上げ=開放、SELraw=H ＋ 引上げ=開放、禁止=H ＋ 引上げ=開放、禁止@WE=L ＋ 引上げ=開放、禁止@WE=H ＋ 引上げ=開放、禁止@SEL=H ＋ 引上げ=開放、WE=H ＋ 引上げ=開放、WE@SRAM=H ＋ 引上げ=開放、WE@読=H ＋ 引上げ=開放、SEL=H ＋ 引上げ=開放、SEL@SRAM=H ＋ 引上げ=開放、SEL@読=H ＋ 引上げ=開放、SWB=短絡 ＋ MID=H、SWB=短絡 ＋ MIDの抵抗=短絡、SWB=開放 ＋ 引上げ=開放、MID=L ＋ MIDの抵抗=短絡、MID=H ＋ 引上げ=開放、TM=H ＋ 引上げ=開放、引上げ=開放 ＋ MIDの抵抗=開放、引上げ=開放 ＋ MIDの抵抗=短絡
- 書けない側の 1 つの故障で通るもの: PULSE=L、OPEN=L、GB=L、GB@SW=L、RAW=H、SWB=開放、MID=H、MIDの抵抗=短絡
- 点検の間に実効の書込み: 1 つ なし。2 つ RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ 引上げ=開放、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L

## 引上げ固定＋両方を閉じる段、RAW_n と MID_n

- 効かないのに通る 2 つの組（判定の固着を除く）: PULSE=L ＋ 引上げ=開放、OPEN=L ＋ 引上げ=開放、TB=L ＋ 引上げ=開放、TB@OR=L ＋ 引上げ=開放、GB=L ＋ 引上げ=開放、GB@SW=L ＋ 引上げ=開放、RAW@読2=L ＋ 引上げ=開放、RAW@読2=H ＋ 引上げ=開放、RAW@WE=L ＋ 引上げ=開放、RAW@WE=H ＋ 引上げ=開放、SELraw=L ＋ 引上げ=開放、SELraw=H ＋ 引上げ=開放、禁止=L ＋ 引上げ=開放、禁止=H ＋ 引上げ=開放、禁止@WE=L ＋ 引上げ=開放、禁止@WE=H ＋ 引上げ=開放、禁止@SEL=L ＋ 引上げ=開放、禁止@SEL=H ＋ 引上げ=開放、WE=L ＋ 引上げ=開放、WE=H ＋ 引上げ=開放、WE@SRAM=L ＋ 引上げ=開放、WE@SRAM=H ＋ 引上げ=開放、WE@読=L ＋ 引上げ=開放、WE@読=H ＋ 引上げ=開放、SEL=L ＋ 引上げ=開放、SEL=H ＋ 引上げ=開放、SEL@SRAM=L ＋ 引上げ=開放、SEL@SRAM=H ＋ 引上げ=開放、SEL@読=L ＋ 引上げ=開放、SEL@読=H ＋ 引上げ=開放、SWB=開放 ＋ 引上げ=開放、MID=L ＋ MIDの抵抗=短絡、MID=H ＋ 引上げ=開放、TM=H ＋ 引上げ=開放、引上げ=開放 ＋ MIDの抵抗=開放、引上げ=開放 ＋ MIDの抵抗=短絡
- 書けない側の 1 つの故障で通るもの: PULSE=L、OPEN=L、RAW=H、MID=H、MIDの抵抗=短絡
- 点検の間に実効の書込み: 1 つ 禁止=L。2 つ PULSE=L ＋ 禁止=L、OPEN=L ＋ 禁止=L、OPEN=H ＋ 禁止=L、TB=H ＋ 禁止=L、TB@OR=H ＋ 禁止=L、GB=H ＋ 禁止=L、GB@SW=H ＋ 禁止=L、RAW=L ＋ 禁止=L、RAW=H ＋ 禁止=L、RAW@読元=H ＋ 禁止=L、RAW@読1=H ＋ 禁止=L、RAW@読2=L ＋ 禁止=L、RAW@読2=H ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H、禁止=L ＋ SWB=短絡、禁止=L ＋ 判定=合、禁止=L ＋ MID=H、禁止=L ＋ TM=H、禁止=L ＋ 引上げ=開放、禁止=L ＋ MIDの抵抗=開放、禁止=L ＋ MIDの抵抗=短絡、禁止@WE=L ＋ 禁止@SEL=L、禁止@WE=L ＋ SEL=L、禁止@WE=L ＋ SEL@SRAM=L、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L

## 引上げ固定＋両方を閉じる段、上に、SRAM の足の WE_n・SEL_n

- 効かないのに通る 2 つの組（判定の固着を除く）: PULSE=L ＋ 引上げ=開放、OPEN=L ＋ 引上げ=開放、TB=L ＋ 引上げ=開放、TB@OR=L ＋ 引上げ=開放、GB=L ＋ 引上げ=開放、GB@SW=L ＋ 引上げ=開放、RAW@読2=L ＋ 引上げ=開放、RAW@読2=H ＋ 引上げ=開放、RAW@WE=L ＋ 引上げ=開放、RAW@WE=H ＋ 引上げ=開放、SELraw=L ＋ 引上げ=開放、SELraw=H ＋ 引上げ=開放、禁止=H ＋ 引上げ=開放、禁止@WE=H ＋ 引上げ=開放、禁止@SEL=H ＋ 引上げ=開放、WE=H ＋ 引上げ=開放、WE@SRAM=H ＋ 引上げ=開放、WE@読=H ＋ 引上げ=開放、SEL=H ＋ 引上げ=開放、SEL@SRAM=H ＋ 引上げ=開放、SEL@読=H ＋ 引上げ=開放、SWB=開放 ＋ 引上げ=開放、MID=L ＋ MIDの抵抗=短絡、MID=H ＋ 引上げ=開放、TM=H ＋ 引上げ=開放、引上げ=開放 ＋ MIDの抵抗=開放、引上げ=開放 ＋ MIDの抵抗=短絡
- 書けない側の 1 つの故障で通るもの: PULSE=L、OPEN=L、RAW=H、MID=H、MIDの抵抗=短絡
- 点検の間に実効の書込み: 1 つ なし。2 つ RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ SEL@読=H、禁止=L ＋ 判定=合、禁止=L ＋ 引上げ=開放、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L

## 行き先を切り替える、RAW_n と MID_n

- 効かないのに通る 2 つの組（判定の固着を除く）: 引上げ=開放 ＋ MIDの抵抗=開放
- 書けない側の 1 つの故障で通るもの: PULSE=L、OPEN=L、RAW=H
- 点検の間に実効の書込み: 1 つ なし。2 つ OPEN=H ＋ 禁止=L、TB=H ＋ 禁止=L、TB@OR=H ＋ 禁止=L、GB=H ＋ 禁止=L、GB@SW=H ＋ 禁止=L、RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ SWB=短絡、禁止=L ＋ 引上げ=開放、禁止=L ＋ MIDの抵抗=短絡、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L

## 行き先を切り替える、上に、SRAM の足の WE_n・SEL_n

- 効かないのに通る 2 つの組（判定の固着を除く）: 引上げ=開放 ＋ MIDの抵抗=開放
- 書けない側の 1 つの故障で通るもの: PULSE=L、OPEN=L、RAW=H
- 点検の間に実効の書込み: 1 つ なし。2 つ RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ 引上げ=開放、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L
