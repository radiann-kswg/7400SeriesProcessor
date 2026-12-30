"""問い 13 の別の形（回路の担当の 2026-12-28_resume_hold。机上・審査前・未採用）の、主電源の側の電流。数え方は dr1_rows.py の 82 個の形と同じ（資料の最大の値の足し算。実測ではない）。

使い方: python3 -B hold_forms.py 99|100|101|109|111|111n     （1 回に 1 つ。回路の模型は読み込むと配線の表を差し替えるため）
  99 = battery.py（「処理中」だけ電池）、100 = word_hold.py（番地と期待値も電池）、101 = closed.py（100 個に mrsb5w と 12/29 の直し A〜F）、109 = sealed.py（101 個に、停電した語の記録と番地の絞り。closed.py に重ねる形。main 478cd53）、111 = twin.py（109 個に、電源をまたぐ印と続きの登録の印を 2 個ずつ。比較の案。main c63526d）
電池の側（B12・MAX691A・MCP111 と引上げ）は入っていない。回路の担当の置き方は ＋0.35 mA。電池の線 VBK で動かす写しの IC（100 個からの M1〜M3、109 個の B21・B26〜B28、111 個の B29）は、主電源がある間は主電源から取ると置いて、この足し算に入っている。記録の EEPROM が中で書いている間の電流も入っていない（README 8.16 節）。"""
import contextlib, io, sys
from pathlib import Path

WIP = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(WIP/'2026-12-28_resume_hold'), str(WIP/'2026-12-24_loader_mark16')]
import loader_forms, loader_record as L, pd_receivers as D      # noqa: E402

loader_forms.OUT.setdefault('74x4040', {9, 7, 6, 5, 3, 2, 4, 13, 12, 14, 15, 1}); loader_forms.OUT.setdefault('74x02', {1, 4, 10, 13}); loader_forms.OUT.setdefault('74x377', {2, 5, 6, 9, 12, 15, 16, 19})     # 出力の足。表に無い型の分
WANT = {'99': ('battery', 94, 482.178), '100': ('word_hold', 95, 482.310), '101': ('closed', 96, 482.441), '109': ('sealed', 104, 483.511), '111': ('twin', 106, 483.775), '111n': ('narrow', 106, 483.775)}     # (模型, 記録の EEPROM と電池の側の 3 個を除いた IC の数, 最大 mA)


def main(which):
    mod, n, top = WANT[which]; M = __import__(mod); init = getattr(M, 'init', None) or M.T.init; import resume as X
    got, old = [], X.R.SET
    def keep(base, more): got.append(more); return old(base, more)
    X.R.SET = keep
    with contextlib.redirect_stdout(io.StringIO()): init()
    X.R.SET = old
    f = L.form(got[-1]); s = L.states(f, D.SN, keep=1); assert f[0] == n and f[2:] == (16, 16, (0, 0, 0)), f
    print(f'{which} 個の形（主電源の側。＋表示の故障 1 つ {L.FAULT:.0f} mA）')
    for k, v in s.items(): print(f'  {k}: {v + L.FAULT:.3f} mA')
    m = max(s.values()) + L.FAULT; assert abs(m - top) < .001, m
    print(f'  最大 {m:.3f} mA。電池の側を ＋0.35 mA と置くと {m + .35:.2f} mA（仮の枠 500 mA まで {500 - m - .35:.2f} mA）')
    if which in ('101', '109', '111', '111n'):                                           # mrsb5w を重ねた形。中の書込みの間は、読み出しの 2 個 80 mA を外して 2 × 電流に置き換える
        a = s['書込み中、記録へ送る間'] + L.FAULT - 2*L.ICC
        print(f'  中の書込みの間: {a:.3f} ＋ 2 × 電流。読み返す間と並ぶのは 1 個 {(m - a)/2:.1f} mA、500 mA に届くのは {(500 - .35 - a)/2:.1f} mA（電池の側込み）')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '101')
