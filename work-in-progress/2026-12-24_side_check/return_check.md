故障 55 種、組 1458。片方の打ち切りが効かない: 1 つ 13 種、2 つ 525 組

|手順|読む場所|1 つ: 打ち切りが効かないのに通る|2 つ: 同じ|2 つ: 「判定が合に固着」を除く|点検の間に実効の書込み（1 つ／2 つ）|1 つで通る故障の全部|
|---|---|---:|---:|---:|---:|---:|
|片方ずつ|RAW_n だけ|0|63|50|0／22|40|
|片方ずつ|RAW_n を 2 か所＋試験の指令（OR の手前）|0|34|21|0／20|37|
|片方ずつ|RAW_n を 2 か所＋スイッチの足|0|16|3|0／12|31|
|片方ずつ|上に、SRAM の足の WE_n・SEL_n を足す|0|16|3|0／10|23|
|片方ずつ＋両方|RAW_n だけ|0|13|0|1／41|27|
|片方ずつ＋両方|RAW_n を 2 か所＋試験の指令（OR の手前）|0|13|0|1／38|25|
|片方ずつ＋両方|RAW_n を 2 か所＋スイッチの足|0|13|0|1／30|25|
|片方ずつ＋両方|上に、SRAM の足の WE_n・SEL_n を足す|0|13|0|0／12|16|

## 片方ずつ、RAW_n だけ

- 1 つで通る故障: PULSE=L、OPEN=L、TA=L、TA@OR=L、TB=L、TB@OR=L、GA=L、GA@SW=L、GB=L、GB@SW=L、RAW=H、RAW@読元=H、RAW@読1=H、RAW@読2=L、RAW@読2=H、RAW@WE=L、RAW@WE=H、SELraw=L、SELraw=H、禁止=L、禁止=H、禁止@WE=L、禁止@WE=H、禁止@SEL=L、禁止@SEL=H、WE=L、WE=H、WE@SRAM=L、WE@SRAM=H、WE@読=L、WE@読=H、SEL=L、SEL=H、SEL@SRAM=L、SEL@SRAM=H、SEL@読=L、SEL@読=H、SWA=開放、SWB=開放、判定=合
- 打ち切りが効かないのに通る組（判定の固着を除く 50）: PULSE=H ＋ TB=L、PULSE=H ＋ TB@OR=L、PULSE=H ＋ RAW@読元=H、PULSE=H ＋ RAW@読1=H、OPEN=H ＋ TA=L、OPEN=H ＋ TA@OR=L、OPEN=H ＋ RAW@読元=H、OPEN=H ＋ RAW@読1=H、TA=L ＋ TB=H、TA=L ＋ TB@OR=H、TA=L ＋ GB=H、TA=L ＋ GB@SW=H、TA=L ＋ SWB=短絡、TA=H ＋ TB=L、TA=H ＋ TB@OR=L、TA=H ＋ RAW@読元=H、TA=H ＋ RAW@読1=H、TA@OR=L ＋ TB=H、TA@OR=L ＋ TB@OR=H、TA@OR=L ＋ GB=H、TA@OR=L ＋ GB@SW=H、TA@OR=L ＋ SWB=短絡、TA@OR=H ＋ TB=L、TA@OR=H ＋ TB@OR=L、TA@OR=H ＋ RAW@読元=H、TA@OR=H ＋ RAW@読1=H、TB=L ＋ GA=H、TB=L ＋ GA@SW=H、TB=L ＋ SWA=短絡、TB=H ＋ RAW@読元=H、TB=H ＋ RAW@読1=H、TB@OR=L ＋ GA=H、TB@OR=L ＋ GA@SW=H、TB@OR=L ＋ SWA=短絡、TB@OR=H ＋ RAW@読元=H、TB@OR=H ＋ RAW@読1=H、GA=H ＋ RAW@読元=H、GA=H ＋ RAW@読1=H、GA@SW=H ＋ RAW@読元=H、GA@SW=H ＋ RAW@読1=H ほか
- 点検の間に実効の書込みが出る組 22: PULSE=H ＋ 禁止=L、OPEN=H ＋ 禁止=L、TA=H ＋ 禁止=L、TA@OR=H ＋ 禁止=L、TB=H ＋ 禁止=L、TB@OR=H ＋ 禁止=L、GA=H ＋ 禁止=L、GA@SW=H ＋ 禁止=L、GB=H ＋ 禁止=L、GB@SW=H ＋ 禁止=L、RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ SWA=短絡、禁止=L ＋ SWB=短絡、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L
- 点検を通るが、その後「禁止」を出しても SRAM の 2 本とも H にできない組 29: TA=L ＋ 禁止=L、TA@OR=L ＋ 禁止=L、TB=L ＋ 禁止=L、TB@OR=L ＋ 禁止=L、RAW@読元=H ＋ 禁止=L、RAW@読1=H ＋ 禁止=L、RAW@読2=L ＋ 禁止=L、RAW@読2=H ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H ほか

## 片方ずつ、RAW_n を 2 か所＋試験の指令（OR の手前）

- 1 つで通る故障: PULSE=L、OPEN=L、TA@OR=L、TB@OR=L、GA=L、GA@SW=L、GB=L、GB@SW=L、RAW=H、RAW@読元=H、RAW@読1=H、RAW@読2=H、RAW@WE=L、RAW@WE=H、SELraw=L、SELraw=H、禁止=L、禁止=H、禁止@WE=L、禁止@WE=H、禁止@SEL=L、禁止@SEL=H、WE=L、WE=H、WE@SRAM=L、WE@SRAM=H、WE@読=L、WE@読=H、SEL=L、SEL=H、SEL@SRAM=L、SEL@SRAM=H、SEL@読=L、SEL@読=H、SWA=開放、SWB=開放、判定=合
- 打ち切りが効かないのに通る組（判定の固着を除く 21）: PULSE=H ＋ TB@OR=L、PULSE=H ＋ RAW@読元=H、OPEN=H ＋ TA@OR=L、OPEN=H ＋ RAW@読元=H、TA@OR=L ＋ TB@OR=H、TA@OR=L ＋ GB=H、TA@OR=L ＋ GB@SW=H、TA@OR=L ＋ SWB=短絡、TA@OR=H ＋ TB@OR=L、TA@OR=H ＋ RAW@読元=H、TB@OR=L ＋ GA=H、TB@OR=L ＋ GA@SW=H、TB@OR=L ＋ SWA=短絡、TB@OR=H ＋ RAW@読元=H、GA=H ＋ RAW@読元=H、GA@SW=H ＋ RAW@読元=H、GB=H ＋ RAW@読元=H、GB@SW=H ＋ RAW@読元=H、RAW=L ＋ RAW@読元=H、RAW@読元=H ＋ SWA=短絡、RAW@読元=H ＋ SWB=短絡
- 点検の間に実効の書込みが出る組 20: PULSE=H ＋ 禁止=L、OPEN=H ＋ 禁止=L、TA@OR=H ＋ 禁止=L、TB@OR=H ＋ 禁止=L、GA=H ＋ 禁止=L、GA@SW=H ＋ 禁止=L、GB=H ＋ 禁止=L、GB@SW=H ＋ 禁止=L、RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ SWA=短絡、禁止=L ＋ SWB=短絡、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L
- 点検を通るが、その後「禁止」を出しても SRAM の 2 本とも H にできない組 26: TA@OR=L ＋ 禁止=L、TB@OR=L ＋ 禁止=L、RAW@読元=H ＋ 禁止=L、RAW@読1=H ＋ 禁止=L、RAW@読2=H ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H、禁止@WE=L ＋ 禁止@SEL=L、禁止@WE=L ＋ SEL=L、禁止@WE=L ＋ SEL@SRAM=L ほか

## 片方ずつ、RAW_n を 2 か所＋スイッチの足

- 1 つで通る故障: PULSE=L、OPEN=L、RAW=H、RAW@読元=H、RAW@読1=H、RAW@読2=H、RAW@WE=L、RAW@WE=H、SELraw=L、SELraw=H、禁止=L、禁止=H、禁止@WE=L、禁止@WE=H、禁止@SEL=L、禁止@SEL=H、WE=L、WE=H、WE@SRAM=L、WE@SRAM=H、WE@読=L、WE@読=H、SEL=L、SEL=H、SEL@SRAM=L、SEL@SRAM=H、SEL@読=L、SEL@読=H、SWA=開放、SWB=開放、判定=合
- 打ち切りが効かないのに通る組（判定の固着を除く 3）: RAW=L ＋ RAW@読元=H、RAW@読元=H ＋ SWA=短絡、RAW@読元=H ＋ SWB=短絡
- 点検の間に実効の書込みが出る組 12: RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ SWA=短絡、禁止=L ＋ SWB=短絡、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L
- 点検を通るが、その後「禁止」を出しても SRAM の 2 本とも H にできない組 24: RAW@読元=H ＋ 禁止=L、RAW@読1=H ＋ 禁止=L、RAW@読2=H ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H、禁止@WE=L ＋ 禁止@SEL=L、禁止@WE=L ＋ SEL=L、禁止@WE=L ＋ SEL@SRAM=L、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L ほか

## 片方ずつ、上に、SRAM の足の WE_n・SEL_n を足す

- 1 つで通る故障: PULSE=L、OPEN=L、RAW=H、RAW@読元=H、RAW@読1=H、RAW@読2=H、RAW@WE=L、RAW@WE=H、SELraw=L、SELraw=H、禁止=H、禁止@WE=L、禁止@WE=H、禁止@SEL=H、WE=H、WE@SRAM=H、WE@読=H、SEL=H、SEL@SRAM=H、SEL@読=H、SWA=開放、SWB=開放、判定=合
- 打ち切りが効かないのに通る組（判定の固着を除く 3）: RAW=L ＋ RAW@読元=H、RAW@読元=H ＋ SWA=短絡、RAW@読元=H ＋ SWB=短絡
- 点検の間に実効の書込みが出る組 10: RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L
- 点検を通るが、その後「禁止」を出しても SRAM の 2 本とも H にできない組 1: 禁止=L ＋ SEL@読=H

## 片方ずつ＋両方、RAW_n だけ

- 1 つで通る故障: PULSE=L、OPEN=L、RAW@読2=L、RAW@読2=H、RAW@WE=L、RAW@WE=H、SELraw=L、SELraw=H、禁止=L、禁止=H、禁止@WE=L、禁止@WE=H、禁止@SEL=L、禁止@SEL=H、WE=L、WE=H、WE@SRAM=L、WE@SRAM=H、WE@読=L、WE@読=H、SEL=L、SEL=H、SEL@SRAM=L、SEL@SRAM=H、SEL@読=L、SEL@読=H、判定=合
- 打ち切りが効かないのに通る組（判定の固着を除く 0）: 
- 点検の間に実効の書込みが出る組 41: PULSE=L ＋ 禁止=L、PULSE=H ＋ 禁止=L、OPEN=L ＋ 禁止=L、OPEN=H ＋ 禁止=L、TA=H ＋ 禁止=L、TA@OR=H ＋ 禁止=L、TB=H ＋ 禁止=L、TB@OR=H ＋ 禁止=L、GA=H ＋ 禁止=L、GA@SW=H ＋ 禁止=L、GB=H ＋ 禁止=L、GB@SW=H ＋ 禁止=L、RAW=L ＋ 禁止=L、RAW@読元=H ＋ 禁止=L、RAW@読1=H ＋ 禁止=L、RAW@読2=L ＋ 禁止=L、RAW@読2=H ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H、禁止=L ＋ SWA=短絡、禁止=L ＋ SWB=短絡、禁止=L ＋ 判定=合、禁止@WE=L ＋ 禁止@SEL=L、禁止@WE=L ＋ SEL=L、禁止@WE=L ＋ SEL@SRAM=L、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L ほか
- 点検を通るが、その後「禁止」を出しても SRAM の 2 本とも H にできない組 23: RAW@読2=L ＋ 禁止=L、RAW@読2=H ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H、禁止@WE=L ＋ 禁止@SEL=L、禁止@WE=L ＋ SEL=L、禁止@WE=L ＋ SEL@SRAM=L、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L ほか

## 片方ずつ＋両方、RAW_n を 2 か所＋試験の指令（OR の手前）

- 1 つで通る故障: PULSE=L、OPEN=L、RAW@WE=L、RAW@WE=H、SELraw=L、SELraw=H、禁止=L、禁止=H、禁止@WE=L、禁止@WE=H、禁止@SEL=L、禁止@SEL=H、WE=L、WE=H、WE@SRAM=L、WE@SRAM=H、WE@読=L、WE@読=H、SEL=L、SEL=H、SEL@SRAM=L、SEL@SRAM=H、SEL@読=L、SEL@読=H、判定=合
- 打ち切りが効かないのに通る組（判定の固着を除く 0）: 
- 点検の間に実効の書込みが出る組 38: PULSE=L ＋ 禁止=L、PULSE=H ＋ 禁止=L、OPEN=L ＋ 禁止=L、OPEN=H ＋ 禁止=L、TA@OR=H ＋ 禁止=L、TB@OR=H ＋ 禁止=L、GA=H ＋ 禁止=L、GA@SW=H ＋ 禁止=L、GB=H ＋ 禁止=L、GB@SW=H ＋ 禁止=L、RAW=L ＋ 禁止=L、RAW@読元=H ＋ 禁止=L、RAW@読1=H ＋ 禁止=L、RAW@読2=H ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H、禁止=L ＋ SWA=短絡、禁止=L ＋ SWB=短絡、禁止=L ＋ 判定=合、禁止@WE=L ＋ 禁止@SEL=L、禁止@WE=L ＋ SEL=L、禁止@WE=L ＋ SEL@SRAM=L、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L
- 点検を通るが、その後「禁止」を出しても SRAM の 2 本とも H にできない組 21: RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H、禁止@WE=L ＋ 禁止@SEL=L、禁止@WE=L ＋ SEL=L、禁止@WE=L ＋ SEL@SRAM=L、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L ほか

## 片方ずつ＋両方、RAW_n を 2 か所＋スイッチの足

- 1 つで通る故障: PULSE=L、OPEN=L、RAW@WE=L、RAW@WE=H、SELraw=L、SELraw=H、禁止=L、禁止=H、禁止@WE=L、禁止@WE=H、禁止@SEL=L、禁止@SEL=H、WE=L、WE=H、WE@SRAM=L、WE@SRAM=H、WE@読=L、WE@読=H、SEL=L、SEL=H、SEL@SRAM=L、SEL@SRAM=H、SEL@読=L、SEL@読=H、判定=合
- 打ち切りが効かないのに通る組（判定の固着を除く 0）: 
- 点検の間に実効の書込みが出る組 30: PULSE=L ＋ 禁止=L、OPEN=L ＋ 禁止=L、RAW=L ＋ 禁止=L、RAW@読元=H ＋ 禁止=L、RAW@読1=H ＋ 禁止=L、RAW@読2=H ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H、禁止=L ＋ SWA=短絡、禁止=L ＋ SWB=短絡、禁止=L ＋ 判定=合、禁止@WE=L ＋ 禁止@SEL=L、禁止@WE=L ＋ SEL=L、禁止@WE=L ＋ SEL@SRAM=L、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L
- 点検を通るが、その後「禁止」を出しても SRAM の 2 本とも H にできない組 21: RAW@WE=L ＋ 禁止=L、SELraw=L ＋ 禁止=L、禁止=L ＋ 禁止@WE=L、禁止=L ＋ 禁止@SEL=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ WE@読=L、禁止=L ＋ WE@読=H、禁止=L ＋ SEL=L、禁止=L ＋ SEL@SRAM=L、禁止=L ＋ SEL@読=L、禁止=L ＋ SEL@読=H、禁止@WE=L ＋ 禁止@SEL=L、禁止@WE=L ＋ SEL=L、禁止@WE=L ＋ SEL@SRAM=L、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L ほか

## 片方ずつ＋両方、上に、SRAM の足の WE_n・SEL_n を足す

- 1 つで通る故障: PULSE=L、OPEN=L、RAW@WE=L、RAW@WE=H、SELraw=L、SELraw=H、禁止=H、禁止@WE=H、禁止@SEL=H、WE=H、WE@SRAM=H、WE@読=H、SEL=H、SEL@SRAM=H、SEL@読=H、判定=合
- 打ち切りが効かないのに通る組（判定の固着を除く 0）: 
- 点検の間に実効の書込みが出る組 12: RAW=L ＋ 禁止=L、RAW@WE=L ＋ 禁止=L、禁止=L ＋ WE=L、禁止=L ＋ WE@SRAM=L、禁止=L ＋ SEL@読=H、禁止=L ＋ 判定=合、禁止@SEL=L ＋ WE=L、禁止@SEL=L ＋ WE@SRAM=L、WE=L ＋ SEL=L、WE=L ＋ SEL@SRAM=L、WE@SRAM=L ＋ SEL=L、WE@SRAM=L ＋ SEL@SRAM=L
- 点検を通るが、その後「禁止」を出しても SRAM の 2 本とも H にできない組 0: 
