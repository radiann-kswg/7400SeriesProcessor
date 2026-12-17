# 乗算器の分類変更に追従

`git submodule update --remote --checkout -- collection` で取得版を 3c64dec1 から be62d783 に更新した。全743型番の分類と使用例の存在を照合し、`python -m unittest discover -s sim/tests -t .` は59件成功。作業中のカードと図面は維持した。命令・制御・回路の変更はなく、Wolfram と資料の再生成は対象外。

## 未了

所有者指定でローカルのみ。記録版は 3c64dec1 のまま。
