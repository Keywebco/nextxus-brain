#!/usr/bin/env python3
"""Seed regenerator for the clean mind. Stdlib only, self-contained.

The seed directory (seed.yaml + this file) is the mirror unit. seed.yaml
embeds the full records, full ledger history and index snapshot
(pointers/hashes only, no secrets, no Astris gold). This file embeds
hash-checked templates of README/schema/verify.py/build_json_twin.py/CI
template (TEMPLATES below, generated - do not hand-edit; verify.py
fails if they drift from the live files).

--check [--source-root <repo>]
    Verify official-copy pointers + embedded ledger chain.
--regrow <fresh-dir> [--source-root <repo>] [--date YYYY-MM-DD]
         [--force-overwrite]
    Rebuild a COMPLETE mind in <fresh-dir>: index.yaml/index.json,
    schema, verify.py, build_json_twin.py, README, CI template, seed/,
    records byte-identical to the embedded records, full ledger
    history plus one appended regrow entry. Refuses a non-empty
    target without --force-overwrite and always refuses the live mind
    path. Refuses to regrow when official copies are missing/drifted.
    Regrown mind must then pass: python3 <fresh-dir>/verify.py
    --mind <fresh-dir> --root <repo> --require-git
Cutover/restoration is authorized by Roger (or Regent under the
directives), never by the seed alone.
"""
import base64, datetime, hashlib, json, os, re, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE_MIND = os.path.dirname(HERE)
DEFAULT_SOURCE_ROOT = os.path.dirname(LIVE_MIND)
GENESIS = "0" * 64

class YamlError(Exception):
    pass


def _scalar(v, lineno):
    v = v.strip()
    if v == "":
        raise YamlError(f"line {lineno}: empty scalar")
    if v[0] in "&*!|>{}":
        raise YamlError(f"line {lineno}: YAML outside constrained grammar: {v[:20]!r}")
    if v.startswith('"'):
        try:
            out = json.loads(v)
        except Exception:
            raise YamlError(f"line {lineno}: bad double-quoted scalar {v[:40]!r}")
        if not isinstance(out, str):
            raise YamlError(f"line {lineno}: bad scalar {v[:40]!r}")
        return out
    if v.startswith("'"):
        if len(v) < 2 or not v.endswith("'"):
            raise YamlError(f"line {lineno}: bad single-quoted scalar")
        return v[1:-1].replace("''", "'")
    if ": " in v or v.endswith(":"):
        raise YamlError(f"line {lineno}: unquoted scalar containing ': ' must be quoted")
    if v in ("null", "~"):
        return None
    if v in ("true", "false"):
        return v == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v


def _inline_list(v, lineno):
    if not v.endswith("]"):
        raise YamlError(f"line {lineno}: unterminated inline list")
    inner = v[1:-1].strip()
    if not inner:
        return []
    parts, cur, inq = [], "", False
    for ch in inner:
        if ch == '"':
            inq = not inq
        if ch == "," and not inq:
            parts.append(cur); cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [_scalar(p, lineno) for p in parts]


def parse_simple_yaml(text):
    """Parse the constrained YAML subset used by the mind, or raise YamlError.

    Grammar: 2-space-indented maps, block lists of scalars or maps,
    inline lists, quoted/bare scalars, ints, null, booleans, comments.
    Everything else is rejected loudly (see module docstring).
    """
    lines = []
    for i, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw:
            raise YamlError(f"line {i}: tab outside constrained grammar")
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent % 2:
            raise YamlError(f"line {i}: indent {indent} is not a multiple of 2")
        lines.append((indent, stripped, i))
    pos = [0]

    def peek():
        return lines[pos[0]] if pos[0] < len(lines) else None

    def parse_block(indent):
        first = peek()
        if first is None or first[0] < indent:
            return None
        if first[0] != indent:
            raise YamlError(f"line {first[2]}: unexpected indent {first[0]}, expected {indent}")
        if first[1] == "-" or first[1].startswith("- "):
            return parse_list(indent)
        return parse_map(indent)

    def parse_list(indent):
        out = []
        while True:
            cur = peek()
            if cur is None or cur[0] != indent or not (cur[1] == "-" or cur[1].startswith("- ")):
                break
            content, lineno = cur[1][1:].strip(), cur[2]
            pos[0] += 1
            if content == "":
                out.append(parse_block(indent + 2))
            elif re.match(r"^[A-Za-z0-9_]+:(\s|$)", content):
                item = {}
                _map_entry(item, content, indent + 2, lineno)
                nxt = peek()
                if nxt is not None and nxt[0] == indent + 2 and not nxt[1].startswith("- "):
                    for k, v in parse_map(indent + 2).items():
                        if k in item:
                            raise YamlError(f"line {lineno}: duplicate key {k!r}")
                        item[k] = v
                out.append(item)
            else:
                out.append(_scalar(content, lineno))
        return out

    def _map_entry(out, content, indent, lineno):
        m = re.match(r"^([A-Za-z0-9_]+):(?:\s+(.*))?$", content)
        if not m:
            raise YamlError(f"line {lineno}: not a 'key: value' line: {content[:60]!r}")
        key, rest = m.group(1), m.group(2)
        if key in out:
            raise YamlError(f"line {lineno}: duplicate key {key!r}")
        if rest is None or rest == "":
            nxt = peek()
            if nxt is not None and nxt[0] == indent:
                out[key] = parse_block(indent)
            elif nxt is not None and nxt[0] > indent:
                raise YamlError(f"line {nxt[2]}: unexpected indent {nxt[0]} under {key!r}")
            else:
                out[key] = None
        elif rest.startswith("["):
            out[key] = _inline_list(rest, lineno)
        elif rest.startswith("{"):
            raise YamlError(f"line {lineno}: flow maps outside constrained grammar")
        else:
            out[key] = _scalar(rest, lineno)

    def parse_map(indent):
        out = {}
        while True:
            cur = peek()
            if cur is None or cur[0] != indent or cur[1].startswith("- "):
                break
            pos[0] += 1
            _map_entry(out, cur[1], indent + 2, cur[2])
        return out

    if not lines:
        return {}
    result = parse_block(lines[0][0])
    if pos[0] != len(lines):
        raise YamlError(f"line {lines[pos[0]][2]}: trailing content outside grammar")
    if not isinstance(result, dict):
        raise YamlError("top level must be a map")
    return result

# Generated templates: relpath -> {sha256, data_b85(zlib)}. Do not hand-edit.
TEMPLATES = {'README.md': {'sha256': '6ed4ff3b37fd8b0dd90470019033f8f48c58d197e7db75c90995e0f8b86cdae4', 'data_b85': 'c-nnh+j1MZ5q-y3pt294EOO|z*G@{>+LR;9u@d=G^4h69ncxgaVl^C$ff><sDph&P2c+_a`z1Nu4Gf2}lb1C~VH$lseY$7A(?4&lzNoEf^efj?`qzK{M>qC!_qmU=WiYOpZ}GEIuO8}Hn$^nJ)l@%v_~_~E`$x0ypBDOgFsn|le9$+3ZG%45(U!icW_EA&+H|(iuYIStHmq%>OVjv9^-bsMbUvDW)O#BXrM~-4|8=w1-Nr?2KfBmPrAR#=+}bs!)_;5U>RMN(GfNY#uH79Zx<*50w}B{AmL8(@<ks#tzP7V6Skw71RhN7{{$ztW!TCyWOa%d5S6k>?uV$v~degaPt?z7bD`!LGbN0^Hedl~*!d}PDw((pUUHW#fcP8qkrALC@n#z(Y&_iEsw>?yZ<d^-{G#9?Ip9}aIR*^3?{$2L2?$pvohsWp{cB^an`(NySXP2d)AH`uxKHiy7&3seu&-kgWkDW5rooPz)Z65;J_`+5&lXRZy-Ntl!XZgZPuY%u-dt2{t(l-UizcsOgS_*d9?a~HuD^7p0@NOtK@btNMovyr%8s5h9HQXY)lTnBshjW}8XXHva&9}I*b0u;CM(%7~Lpppy-^c<zSOAABAJ(REU-0cX+LV}W@Jl#$&)3$Zv~R4&XINwcVqcMy3jIg6)^)0Ox0dwY_H?%IC}r?n0st=+`bz#N*>`PrNV)F|{ony#4zYuQ4<6`uK5&MtT!`HiQMY%d?vtnQOmO^>`~%aJ);jhrk_n~3`4TOq8>|$mezkI?Lss)2$vpfDK@{Hfk(3}geOr<9a{Lg|71skjS?Ko-zPY%ul&wf0xDuI4Wt9>P29uP4x(rpEqP`KBoUIbQM`ZI`N(v-?J^}F#g$c`_rH3VNpuZOrnvof~O6jV<2iy87@~YcRA!fUE@K@ZJM^B#qqtF)~*C72U8WBQDD`}XkgR_H^0iw2mCOCb{X_qU#>f4$V3PtERCeWxt-6D{W$&}~A0cedl!-k8EEpMR>{iDsAONv4Tq5DJhrn<850aUScJB)_q-5j3ms6bZ|Pw|hf9H;aUX88ebhsk7F@(Aa`pmNle1C&CoilK2s>Q}b5^r-z@+7@<>EHpJxtlFn|u}h#k$NsCV%RwEbhx&p1@vbvnA2kCj33eU1gwa^f4>6n{GH6cK*7|7bK})*Za)#)>sm&5P!-UKHgg9ku;-?<?Q^8PVI$u$!C#1v&M%FU<d4ueU9dbQOf<lx98GlLHSI=I*e|C-FR%Xv$+_`Q8@9ccIUDbZ4JG*Ub@)8VRQ2xwIH(zjB=O`S*I|<<m+o8gwmJTu~^-wuAS7}E_7sVPk_RD#`F>*hgv6A~@zpWQ~GW<=qlsPd{Jc9kyJ0R%^iJ?wX*{z54z?F;xZ*S&pA2;)ejI8?FQXx}Yq|!$;mmV?Sn!PS-<F+iM?|kF89&x-Id6HVNqZVvj9d+&d3f5W2b+R)^fT!g9%dh$v5ECG3t2N<0IscO3y4;v%jjU^1+f+lP%enIb)FOIJoDUzXk4t_MQLrpU;G)pawvdwXM3TH9Avd-Qj^L9q)@|*~ptsq4vavhl26wtb{f-mZ!fU~<gWq)<()MaKz!%A&Lhaj5nuy^2(&7O`wxk+Or4y|biR21>n=g{sNR5IKHkZSUk-1H%SZL?~p$K%Leos2R_QZ99?FcbFE{;3s4)P(GiC9CiHMe%0LXmV3inF9)8{8c-LCP88srnMC&~1Zl=emWur--XWTZ>PmTkX-(l$z-UBWAHTl#bL%A~GHP1ENAQpwMps*6(kw@i$=5+z=g#nxLg136zCfGf#1oZzF*T{z2@Jz-7meq<%7&6Vwa1X|_b_QmZ@aafQweCK&-4l2=KD<Qzx+n0Lu3J^AyyH?OZxL|+LV8%qUFnj!s0Ny4$_v#D6yy__EaW)i!qc1zZV+Ifrq&bOZ<CQT2ug{WR!9dJQzhX=bjr~iKB{+UI;`d$<F<3OFJe4ioQGf|2dD&U>Sj%E=ojJe3iU!re5c01P$!pK@pzi7mY7#%tc@oWyDKo`)J+9E}foiB;;VK6Y6!T5Rp4b-HE52h(KcGds%&UDoN;t7%rN|iPWB`s?YKu{@PB#-nYgW<eyZX3UAxJXcx`_|$g+w@z4-m>m1g6JHeBG}m1%(P$xQJ{D-m0JW!Io_Of>tME91B=njrB|Ue68Rx`2=*7WaXUa!bT#rHc?P(iwT3_pq7O~?>Uo?B4^ikMEyWSt3XBS!5dE7t0b(4bA4T~#za=a}HJ2bgXr6br;Yd$V!BA8Q526s_4AO(433CegNz#w|Vjt=(gaQUzW*w*|CYHEi>`*lFX!IrFGBA{VBDW;AB?!nv6vGX3-r6tacM^r9Q1qBY3J(fBJJ*ZZEQM=^I~LI8c1SnoPDrYXl5r1@No6V$I1~J*3SS4;?UVm<@$$0_MN>iH6{3R)Y_BIYb5zxkHF3@l&J#A|WR2n#X-CB4sq#()O{I_1BzvW}UuGgCD)57r(T;9Jm0UYG2_Z)6Q_sK!j;AV$Cpq+<e+`c<GYTE?JD@ID4SSb(?6K!lO``h{lPo)d!5X=$CyV#5KV05iy|}u3K6`uhdZEzt61(NJG$}D@B8w+zpAZU<fX#J`Y&$rXD0g=1X)^Fsu}eFQVBGheOlhJ3kD}bz(tt^h!A#kdn{)A8gNJF{RTwyJAnHhe^aLO-1b-YnWOg!3WMqP`Y09IlDAc=`&t}LaDFP(kzLSz=f0cXT@_h4-ty|{~4!H<uZn=uax*h?6)xgv{&;#gVz%jC#(f5EJep-fKg!ba<>;Q1MVxWa%;+CN>F}RgQg3Kyl^F}|Ms(U3c&0LLWn}~bxU;*dvti7#auzvmK=L3#15UM}9?q$E!&)OCQx4ez|n=Eni!^6kpnHjRKL=Jle(>=|!wQF1Ye$?j|!=j=n-N(oTe?fe0F=(>j!B}OI$Gq>bs+pTS1`CWG)GG7~kjXyCV4bjks_x||;s4oaU6PJvq5Ok!VVV{_0US4NdA=s2N?jV%cBUC7fE`A?7+AnrYV~9Qy2X+<4T-4|>Z%E^dhFZ~-#qYA@R<%#oJ;#X;Z70>WWixPL{Lu|KrC2HcRa~(YBExy1Nj<Q(|OK2=2JCoGic--&=b^fV8R*1cm$v3;pTiqa`8|mzd{+K{tfSGDp&EY2CxWE6FN74_zllQsoW8b1JY8WS#p|aHTW#rPYa}Q8|>XjI=v8xT<|gZMSETVbZI<8%d44foR2UwnZZ5cQ2qdGxs4ZXr+P!ogJhm09JT`P4C%7xNU%_-=R}7X>;%ZtM;_4mb8f%nT;V!v`Zzd#iRj&Cjc7GF(u?baC!pimNQRo^KOvZDog#w7*pZ;rI3hABWms`91eu!u799yQUDzuCGC7lo4NslWS`wY77E&#ZC&UucOtNK|4<6GA3JuijFp)5El_H<e=Z~;~(c;m`*s(9(Uti}iAueR7LM76;F=8J_OUy*FnC$SLps(v}S&9>5fg*E;*iMJoinn58+PDFP^G+^vdfBSRjg5&iHeQu!(<7TCo|48B(`ZC0^nC}6IH(eV$3%bdMJfqIkXqot77&!1%V*DDT}~4XovMM|CXhNJ-Gh;!`&o)up65fOF5bL)dwu!yCCC3vAK*B5;^G&EmvrF(j#K9G)2xs>x`Iuf4w0m8IdeQMmdxD`jAz*3B~{h8;@8%F<Y`Q@eVB++5lzyVjuuLPoT{%XAZ;7bipJxB6qj2aYMl3NF)t;p8b}#T^3*2KgwoN(i3Zk9Ljs1S(`?b1TuQt>bHK#@M7vDOV2O-E8GmJ-rzSNnd$mgKYq<vpif-K$hf*A50Af<U3MeNY>>4%hv*)}Y6f30R@O48^{ptk)DxdF)eYnGnU!RRU#)AU|X|fm<`KgSv<mQtMFnxpOkJt+VqlFfJ4`@j&W{u%7U0`YF6FJ=v6$%tGeY6smlpa*gVn6rTk?A8^DE{oI(qxgs*GENT3d`n{8Y-Hyljb9m!YkF-om1pV%5FnJ9=QE522l3-a8HfOGbfaMlh&I^bTYb7uX)fdsdXI~?E!sir2N@ei*?o!wFraYDK)|8BtCgB<2{j=d9pSQ6%_ZRr6CivS*6X4;&%@*t)x;$Qn$IWRD=9wUiO`|*@48;OATbC(4mPB+<<N@znJQqDs6qzba}_au28P!{tz5C6ghUa8Z{NVB=)goUVcVzFy3{()v3#74B=IUet}`~3(v(S4(s0Y90B2M<Q48x{AS>$2kmV!SNrBM3z-kNpou9H?Gt|1P}dYLL*T&gd*~a#`ihbJ;^S`#9K$|jG8!#%O5Kkr@3e0O)DV8cnin^h?_M72>x_4||L=x`i9fEu@WA|C_z6GCI57(zj`)%6`e~82m3$Zk5k*DS57IOPeq(s;Ou)>Q3QPWcG@$Z35Z;?&sNhA(jIx3UxkY-*$&}pCy2vdlm1qrWXwV!^Qgs^=LKm~_bT2Q`^qZrFWhyDoav7Pq+{grZ4Mg#Z5+R`npQ+tL^cNfa`TY%v?5wB)pA`DJTdk6;M&HHsj<C=lzJ3pJcn6^;)$!|?6JAPR0MLC(?^MTUyvm|_j(~g`_Wf|1V6uKwSK`>T-zSrf-&78yd#Z1tIWLf}1$|Pb5B$qSW|#LNT;?H}6%v7xGRfEu;77rNU+vFQYY?cZ6QU#_!C;A-B2hk{Rw!wpCJ^D*x+l~ti5AJmc2v^0uCC)@<*i>OnbNHC{X9#nfjRr!=@LzfBg(~=9J4MNs?3T9oYZQVxLzdinh-?^x<yX$rjF(f!LL2+YW&I3{~4es^m6$`|N5_g(<(GG8b<1Gt%S*CeD={W@@Lc}0wcLVGrZyPX-cojxu7B<OJS1zn8<jHdkEQ1Ir?-|<(J3lmLK%J|1m%xM!o<h&l4GAJn?4|+@u#@q=_^Vk@Q4=>P^7OTFPyfimAs)T&Vv7Z{XPS'}, 'schema/record.schema.yaml': {'sha256': 'aaebc78a081cdf6f5acf8173bcad3914ce92ed534120beda0a0179ddfd6713e1', 'data_b85': 'c-oCu+iu)85PkPo5Su*J(mDy!09_XWjK(O?CMn>)v|Vf$TxoX2gd$~<T3fjQ{fK^HzochKUDmNTh+%*d#TjzWoH@gNB(A8it`xqgsFvctfBqGPCTT>iOquo5>peNItPxL79*Li<2~HM45N5l$?#x9e{_MMXCu=S0)(7EbP=4FZ1(qp{O()1~tt-fji`TD(-3k>Ja9C*TsTA+26P`jQ99_4{r5T@z&^3gCOj~1UWC-Mp=VelhQU?CmIJ+k!O+gtPYASc+){eGV<gIQ4&OR4^UcAAsZSblj5h@aeH6EcTgS~c6*0pp(dDy(8B2YO$xf}fg;io_sCt^G$KMRoyRf>bZN5TiW(UghSsOuJ^VYpz`BG!d?`$ztx$1ZUD5>L9_z3lzG2cCz1N^F94d!Y77xK_sz&O^%&2)t~Iz>ivOoJ2zKwex{$JkTDY0+il$P(csRy@zp|LK@`v6SA^Zg#xmZb=sz}Uh2Wvwn*b-+*oCh6%lO2)f$@oSf_T%jHa~j^U=RYawu|m#h^={@KnI)BWHerlR9N~W9AoP_BYU5UgUqRPV=SAKRn5Q$XBP2XP=`b;|E)&%R($C^s)qA)<>R=&}9R1Sr1$`M!rfeBW_=uCw)o2rtKn%*%<ufDH|c|efpN^*4>NJ*nqcLjS|HB8G@l(0IIuzK_G1)6EHSiA96}Z0`7pAV(F-{5x6SD`np!AE?>!K-@jOmiyM3I40J2&h9jQ+O5F`@3VUYgHr%#8-*CC~+luJ<L0m+?-Pe-1MBZe+U44B1<n!a%7<r=%*JH9j7mbz$RaTb>U22_sSyNtA(v4+$E|d{F1w<+;-lM*I+tZD<n}J{Dc;*!UHy!N7^Use*yVmJ@Mz&!lOMD2frL=M{osvAg=79W=m1L-u5B)?RZrL_k6;QDpx`G%-b01ff9Nd=cCno${P~C)1s4c!4n)SXESj#NzD@ZJ(X(r?j+450R2N@jc*Fe;$BtHhlXUhgxN#}A^ezCk<Zzj$zN7A->;PqJF56}_C)qseVG&_p=?YUUcO03JGl4l3fJusAw#vNH^@O>&1iwA2|A(|+zv6W$i1CFNc4oVdJ@=oAUY;Z$le4v1X^0;&MW;HmNj<jY4;a$1CMM(F=nkV};=urUz%s>JbNMURye5Tn52FHA)WFinpzA-xY=!a%nOVk*Dynotb(sJjlYAB3BhaX5=O`)=YN=qNsLp?=KwK@!GN{c3#Q<(u@Vi~NZX?ZNv1nZ%<Zwf7KIBn5L5AiPH0lcl1_tCO7Q3t48jS)-JAs5KV2I9b0Vk?#QeauBHw~;TbbnCMHI@%AHevrGn<&>t|hE2XDMtfuEJ_AnroW_jZxq1L*x<<{GL-`!3t^Rt(O^EjEO8P2G`H#<>LijmaWKZXFTnC3rgXJ}H>CyDP8j*|r`anZpU%vYJ@+xO3g}@)`dvDz@z$NJVW%Mu}?HF%)fwH)>Oea4VJ2K=^X83>cTznvBee^c1Ip!`Aly9N2X@dq@{PO#6Z+Rxw#*G4{!I;TcbRFpxZ#?i4`*XVVrYy~QwZbLsbeO0}meG130@`_hca}{95t^MuFPzz-3jMrL>n|@CEahl{TzjdWa%eUBBYFp7%E!+W@uN_IV?`Bj%POFO95h5v>H5m!bjf|j@YNfNjbsaDpXd|cdi{X7fm<Eo<N!g!cvJC4Home^7NDcZj+0on9!|<WuP!fMy}6v%<Ijt1`iYRCMwKqt??B&mxKSp~6-o>aqT?jPeC$;IV(V;;ih~^U&yfep`@C0m3|rj5xw)D=_R_Ox7Npxzn4SC&Tsdd{'}, 'verify.py': {'sha256': '620eac3f9aec8bd7a7ba4341f69ecd1a862bdd6f39f142eb894fdcef8e3fe005', 'data_b85': 'c-p-^{deQGk-z(|K-gYQX7ypa+q|AOPM=@aX|~Po=5{x|%PFcJB|<i1id0BSwyNs>_L~m?1o$DzdA-Z)>&hfBGZ+l!3j^>spAFYVKAgqrP^KHP+LrfO`uj7_^Zq9DcoEB7EV5jb_fpIg8Kz<xr_n%sETbfzi7ZXF1Mxwwvb^l$A0v^<4fK&wTo!|~vzs42y?=Z2>CO9h;^U{APd|JVKERhnDUxs|lVBv?-n{$a<~y;`*dF8ZUWDQ?%O4g=_IOsx<thnFDZ-L)59jd^|Ls$c?LapiY?sMEynFvi6f#-#!+E(5%Q(Fg>$HrMv+^GL8(486;<PBkB#{vU9^3)e^=znt6%Go3EN0uYB3nwJohdXe#Y*POxG3T*6=52QNG>w~odcQ(_#?jmFkG#R`(ZJ^m(e<rz?84=<@})#ewc2>B8-!DE`@vohKWl({9+~Nz>m3z;_xobins_yXMHhe&~XZ|f4q77ow&=x<uc4iq6}w64+xmwXF2{z;;@kLqYUrh|7S@ye>fAOn1@M-?~!z|3|H_oTCb9Lj$C<=TWlLfz??{?CGZai1=M}G{mbpwpKf3G00vKR5hu_h*}|L@{T0BJ(JLTuu}%_^%XyYZ0!O?IM<6#DyhZ3RHDwQ8|FVvAeu5NkS4gN#*UJLH`wuwDFgNA87|KnStdWYr{60+Y<WP&rU@1XRqw4Qm7VD%8kia++tFSC(o{AS@fpmsT34<-?_lP`91aLv7QJ9MehFu`tt32C4yL2u`&}5Yj0m8i~?!%SriB+5;!{^y@8JFVaMgLwt(Ojol3I7605Tt$qSo%O_E<ncS@;*x<nfJsxPZ+l>7&3z)1U<xX^@lG2f^LFx1yb8Db16aSN=dVdGXhcpQYz*sJlVRWCFxLxP}Z=rK$MD-JAp{S)X(_&eOTO!GNX<>MbOm{;P?A#V)}??89o3tp&-$QRb)`ZGbOXH#Mf`c8l(*HklX^4g@j@BBe^Q?N8%zFi1&*{0^%x?7$_W3GbA3t!6KKyH&8E2AY``20i>|NkbICW&F^`bBA;gxmR2d}u&iDQTFt9GPGNvQy!+ejhd1B6xqaRL{>{5eLPI5^APfb~aV1Q!>hEMe&E*0ZQDn&m#sG`~?FQ}hEf8Cf>ZmyN3K!2BmO4nXEQaQ1G@WfV48(y8=LsoaB|t1FI+%bABq;*E&Jj0C`V%N8SUIRm3Vw=8L}9`K=%-pJa7loyNEr>b;W8Q0uho`j6kby^M%@!UHUL7iwaS1;!k=fL1z|PZOIY04E6}ieIEnKljF*;_g7zr4I2;BBpi6m|!?O_(@r$?|4ALGhv+r(S|M~Vq|4VrI6)clnZl)w;unOW72SV)RXBo~3%w?8>vPr~WKE8j~<MoG=4k9xLyeMittv_ITP$4Mp4#aB-JO#E4bNL9wNcb0JI3I!p0hL=Z0|=m33Hz`b{s4e{$Kp57phujNZdOo4wot=-K^%O6%mrz<0|kRaNAgfIS@^<PBGGijktFGu<*0IBfyl|IAOU(p#RCImRV@5voadQ4AIPeVMOgvpX<@$y$;<L>fXpXC7Jw;HoLAE?<Z>pXh=zcSDuzV(P)!y~0}ux|lXxS^Y6@SyCE>%VTEtJU0Ki>NhF~kg)e3ZCpu`M>OJe~r+HMvkJAKALus_`1yncH-WL0mp@vwY^834i39Z9G&g$|a3TGPgepoP$57a1-E{0YkgOf)ziS%hZuha$WK^{iYJb_SG%26D%!zt9hv(9aCOe~Az1=T{RTfc}Gb#E&n@z{9fqirZJJZ-UOxS-eD8A}mU@h=u&(B};1=FTo-p8^HhRiJyxMmO@sb&;sk$Gnm;qta|v3w(TF#=<JL=pWBb(TI@Vp0$xve*#hi)947c%ZeW_h_~37Vu*wQ}zCZixn|H6dm(m}gsIW;6egyqsGpTw->v>7P0cjrQTWYWcUAlBoFxcrwFzD!()u4|=MIoaZHSvuq%$l#}zlxGkJ5?i#z-Dhn@Tisaku!|1zrA_)XU$bu`X#XstZ*6;ty)LZP+;P6^$TSXx+|;kVfyy=)3@&xpV=Hzcga(;4AV9Ln#Xpp54RtG`0f+;LJNZ}A`r%sI<eKnpX-zszKo#ro7d0{dgO9|CIY12&%M9D`>+1^rvKlQ7yWVA|HnoD-zVzd{^axDdcoPpZ*SVVjiE)@Urcsiyxe26uiw9Y`{vWZmM<@;<%iqv-?z2{Dj4&0(4V{**8aw>uWvrxwsrj}+P&QO;s3AH|6}7n-@d#3_y$?zU3lVi@x@C({q_3~ucv>#{gF8r(^R2-!+*=TOr$H<#TxxvmgQ`n;}WS0jkgK&n0(bKC>15B##TFjp}B4WU_1kCtd$rM1l}`E;tJP3(U?7^@NTb1^5OPBet7fY_VtOQQA6lLxj*}K`}X_qkjdZQeEJr7H1=4>4wfv{tZ7;E5BM*#3I+~p!<Ll=!<?<-B$}einxcZHb|}`J@l-n)U~yRt@&Bh33<8+R+1VL55#a6o2&CMi#q)2U=HLdx2qAL8ez-`WSp-hkl;aS81MUhqhiRsoY+$^b0Yo_Q$`9yCyugPbK;FoZ0`U)6iwe=gBM)=Op!OrMT&r@cVjZu7GrpLh8}0q>^UwbI)o%YBh!ksq-%57h4#G_QwcCtGR~M7d^1X!-h7#swfljY~?wtn}MsSNp4sX#Zz9w@rNU|_0{7qoqOX8$340U@RB_0F1C|iT)(*I?hq0_;vA(~&>G%LE%G{*%6$e?L`APvk}nFqfD?;%W}lh+WVW#srb8RngP7RDI8v=q1^z7$vJA|R2Q0qFX+)~C}4TDs1cCW)Kz<*0u-fgqDYJ3w}hE9bnLYBWtKTpJ|KCTnDqb(Exa>dp{|S_y)NvB>#IoO2upkr21CBn@%<UJB7S681k1QXa!Q2sdiY%Y03`Xb~obZ0W))k6P)Tp!G4tCl3(xe*aHDMK1uvrr8<%TrI;IoL>ELiUXcvl+{oHO8jgVPM*oa5)(4)<1;3T=QOh*V9rs^s41-}8xnnN(iqQpqO=&uC%Eft2<_wa7gW#_U?K3}8{{Ij!GswFWOY!00G<O=K^eHh%AgqgFU|H|&oc=JXyEoGk_PO*`#@Om3duvO>s2ZQXmfjElNZ+j|Ev{;J#k~LuUBTWXpAcyBK4f8sij2Fw1_eMouXCpO9+V6^nqLbJ-+8;Vm*@uzH=c<%qKulw52vn3VSgea3>vN0fhHwt$VNf#R`^XpR-obpA%b@^rE>hFvwH6FN8<$l{gpyfgZf9hBHignN%4j8F~Vj7J$q$OoA31uK}`RKwxgcctTi$>l8VSQDZKD<_Isz))9m_KEzdGnPCbLwDBC}F1-r|nltn-(o&E}899m}vIrlM(U>5Um{ug74vH0oh19`^pzYFCmEKP!sUzrmno^ASltMgY<1DpEi)IC{t`UQ?hOBjDTEQ^%Z%4uZrmnJ4-NorzR*+~$0S)SYKoy9-{y9h(ttY&|L9P1yo47iC=&H|-|J|#oAJbp!q>MqBQGl*24iMw@dhxki&x{g;M$rV39M0#(ghiIth?Eb0Q(qFqF|>!q6C4Ns1apT2rndnL7isbe94$GLbw!5-dlBaavX61vT;ew{PK1UtL=PAtgQ;<^W<_i;*z2?F_HG?a=YCfcQrPlo#Y;s`gNC}tWSM%W=f-OeV|+OwCE53?fsksiM6E9x?g0;o*+-^Gaqq0P1*i<upvHT<bA^K)y0J+-h{t<~mBc5orcFiMm?5qG*SS4M@TbFT?FXU8cA3Br8Z4;s0RN+;Sz{HFIJ2$?;usoOOk*#}0>b>chKMB=tjc9$APlqa%3I9Ri>WEk;)S>hT-L~heG%=4*rDs>#mN7u_~&l}ucy(r3_C965@WV~;|)&rloFRdHtJRUsK_yPu+ckxD%)pME5@f%YZsbTvg%K?gs!hG4948!%cH_<);mo7Ly!Hty4(^Q2RNj{@93^*d?42a8g{oj$rW>Umc;JCb^qIDWc)Be-|UclV6(a~)P0*;7wx{(1UqOAMa<&1<bWceni$mlR{U?tX%Qooz9W^v$p6#mr{aY__&f;y^jk|h>xOgr%s_@s)j2SEBsO8Pmghtp1f>eYc=Sa*_=3hgO0xpZ%fVfqtylgfENlJy%ApG9FDCvxleD@B$ZaFqBqA&&$3!*tMCZynaaFa7$QUR>k!!J{O@(s+%U7L9x>$rAyX+qW-NUO0f|VxM4obZql4Gis!YoQhk&Nql#Om%uY1p%=^V)&#o*jsr&FB-|&*so=y47NLNv@e}%bM3Mwq+6ik1TeFZ9c^`cUjnmt|An!#bSfqt@D)fAy2d6ohq*IE_-dgu;+R)f&ZB}S`qr$wdK8@7Q`DLm{$i%L4t9W_8_!~xMI=FS~00T5ykWJ0BWzyRzTxMCMLNOqAYq&1kAup{-T&-I@sU1ISUK<h7)GmKT}zAWf@wMB~|XgNet=@rvd&LEb?p_7a8uChozk#R6tNr&#Zjm-_R7$C_C`+aMWgawN>lWPetS`i?+Bb9>BCX?gcf{?gV=cFxy@Q#$%D8-6WmbjMmFl;Ui37P?ncdECIPj!g1dbgeokvytwwg9_FP+UVwEW#X6VMu$ag3HPP+NjM|AC@Wzc#*akAiEkoa1my7-%!RsB|%cm&51C0O+R*gCfBg#-ru|mY>Y7AA_0O7r=PHIjG)#qg3R;Vt73gq)zBNJgE76(ENJ2|o#zzUCi<%p<h`v&NFmzCdSp#5vJr|Hv<&BEIep|DPLod%9Z?2tBXFcerL@<^aO2`1%bbRGk|30VXA{^K(Nu2UQ@?xEYz?9kGh9JRUaa~4QLRdWI_i%MDNQH&ZnD+W05!OvNos&1Zw;;ISVFfO2@kG+F#`Zb7Q#bn+u&GKzCRg8q0<P8-b!CFC4myr)>(V7~ZZqA0Bedu6iK6zuOW*M6N)dcRaJNbiYpXQE)Ax=%5K+T0{q+6gJ=33mP;cyk{?h%=Ry<F-v)IGepwuwjbJ$XzyB{?75$<oLDv_l&c(Aw3rw7;tT?>Krk<7Qzr)N>4!>;Oj7@oFZi7Ch0Q{*e9`Le1NAv71u0D3k1Es=^+oq|VehQd3(TLsU88Z(cV*A%HPFL*L0q^i+RSvwri!UYTq$+7~9(&9yH@?&g_a12hSVRw-aNVmtZSSgJ-(A6lynd1xar%eJ{#71Fa`qu5n)mK+x+JG*eRu{GC9Cs3N+UUS}5$xfA~oF!rUK!3Ny(G9t5-DlLi-nzSu2(uPnu#TrTSgiG0qD^g6_|F(XoI-pGf{Orc6L54K&BafHXt;OJpoO`hGriyl&(P4FN{|vA4WC^mUIDrcPF2LA?*`0P#SpzJE+Ywwo<P)G0aBn{F)G750Ahy0#P6W{Uidpn>he5}&I8a_f#(S6f;amL`3o*RE>Vb7u?$z$a#>7Ra4|xNmaTo~UmH`ZH&UadVus4;Yf8S}R69*%b}&%Oo!KpFYLACXqX{Uiik^<CKLrvi7d5BgH?ayKK)4Z8wIy@YJDBtG{HUrzr0PRmbqFAXR#MT3A)bY&$|Vuc=;CFx_fDidj_M`>$Kso`K^<;89cr!vJsqli>O>lFvz#FqCi0)e$EKM!L6X8w5*Gx|z((sv<HA4cm?-^FEiuf-$T1_rT@3T)M4SZV4*5I_=MRq|2s$pUG2@=>0p!lWba>p%N7xJBVZZ@zMzu2zYmas%jc*esiQh~pTh5Sjg>cE|wA@^HJus{%^IvtcLSm!^H^EeGZfsm?SI8>0Kr(OsJP~iLgc#OV_8`;etjX5O;M#&{GTl~SZM80OYnV(!1d+3PPoAOUtm0@;cf7FKkf_?^Ql>nDD5#mGicbv!4oKyRl%V1ra!#3dsa@`QSRg!Ag_0y_X0L)P6_o=HeSM(KZhg7{TD?H!C45GpP6rj!O}TQqMu{ngtP$gMc?LOlzXm~SEi1cy)H~G$YCaXMqUGU9SF8`*uvq)3?0?_IC1%}biZ?zMH|yf@p0K=Q&+|So0H4bb(N)3>NH7xFgN}0g>M)A_6G6k&V;S^77bQ3@B!<~lmGdB9r~cT3*60QFzlQ&3f;@;e`slFJbLpA-b_kCCzT@9}Z_+!ouIJ&Z#LQ2&E?4VPC5bQ_1`n=(f8k^ze3go@ORxu@xb5xJ3Qrp~lWral)ayC5QFxRHU!%8+>-)m$cXi_EVRiDED0+cNu+sd<cuyO!MZfR4v*;1|S2q3EKtC4^=)nfoXiuHY;y!!yFv!<4H&O|v?g5=NmLuF&vt-MrJy-gD_TcsEX}}!9tO!uGW&WrfTV<Cxg#f=nK+7jPqXG6G%kFeoiyiT$zbx*8gSjpYuOYO7cG_22rw?iNh&j+g;#SHWt5~c;Xw3`N&V>#jb$`s2ik-?OsfPi$|6Bx&kqn=-(+b2m|Ef#9V!3bV2^u)H|836dRgO3(bl7fEsk8AY>9|4z6#8=5PV98IbNrM2Zy&=RGbjQO7~jgqq-v-QE`6q=6&*LW5b^`tfwUr{s!qGAHRmdCH$k^h`4(ejd}q61K3+_e4~7l+fe!au3=Im)VsE)vn6^`;%eL7?Q>W|C>l7F-8?l*IljeM?S5;vXorC-l{_DSe+kgF<yx$RVY<#X7pS#t}TnvAV2i$6+omXgfQ0LLnNgGCKxv`}}rhzu(l%BUZsmwp^p>9$;r`S9!FrIYnA#GAMjym2NkQxa(rR6wa6zyZt304WGqa)c3t~{aS29?hN<y80pi+1OwnL3LQ-i6qM<M%=zDA<diT6wMl39G-;>C5X1O}iHha#SBUjYyp?-AF-@hZR`izfd%S+p)vOl}K&uS#i#59GH-npvZdtWC_m`F}g8x6{1suo8}ZU*v9ldp{WJc-@!N=t*Yrp-r-4gucgr7NozSUN@I-Rimt!{ro;lB%Z1GGbX4ISq*cS(J!#e#vsT{I=@`R$XjCtDfJcW2s}rOS#~!4qn6X4KUHRN0j8DsS2?Mll<o^`6sbhUZ_mzULHjQwIfCZlMs=~v9l-UB;hH_)<RFVIq4~4Ds#M^gZv(0qV$Q*^<+zfJuN-S9f?uG|E2P4yJTbQZ=nV9aF4$0!Up^74aAoNufN~Rp~>IXCg`+*vZ{YVe$tQm4MN@FLHD0LuB@7zFxrUg^u!IxD4Miy(8Id;lIrOw!ERP?t~cQN#cmEK_BamgIM$HHoQ)ky?xa%kz|L#8qb@c^Yc;C?<BoR4@Twu?I8QH>97{CppF2=<^J7z_W4mm<j?Wj+t_Agz1~S}~d#b`l&)-0C4SHx3R7S3MpU{>zIR9aMydty*$-SQ>&$P+<yChhCn5PeB}yF0Us0!C-)TiW2ynI0LuOxqhJ~b>vwdkaK~8?Qp?DC)YV=SLc|a@tX_D79UR4QUd?JELX*7IOH2ga7aUv;r)<;ZyjO{RfuKJ60UZlj0$TQ<{@_B)f2VEas37gD~r72U#|BJiw!1)wEcaylv7d$6TV!cbDg!xctvN?wnfPH1j0>p9Vv}b7th*8U{Tu%v`0^e#_6OzN`MY!l$vf9NVF%*s{O!%hv(%pwF!9Nw8b1_!l-J2=;B_NcsP-0&3jP2VN#)6r=kD$=Hs{G^@lg#d{Xq&0h#L^^x>r-=+c|yddKkiVQ1>oRt7X}9SVTnHJ0jE^_A*onSc}ZRFyNuPR6Rv4i&y(4QMUH(a9V4ik60gFsp#?Mu7!e-p70&OPl}ILI7nSel2<s3c$`+v4mw)`q~g@4}9e7G}%xD5C%7+95(4u>6@;!I!6DlTp`#_scIu$C7YV$E(_eotnwu8<t?2IRBj_I-_ET7((3A{z3_qC_GLNX`(^e;G%dTlzRu-P6(_s5l>3<CNG6;`Gg%>>@WFHt`>t}6*}iLazPrnPg%%y|tLfYHU>S?+!NN24V1Y%eBfGlQ)^BwOPSc~U2xxI?TSuakG(bQ=N9M?{I@AV_(gn3h6}q_Xdg1~P{9ZO3vFa`#Y-jjH7uCpIe1(n#STqIf92?o$AKb9gh>q@yHc+a4P|P%O`pV#GZizY}fIAsY7tC*Am~r`Oe{+)^O)6D%o|;~A_iHs@8auWP__V=kIa4Z!WVlh^w8i_Dt}Dh{5?Iv$VO<KXKJ|9CoyL(jp&rn(nm%2<;Z~J3Xtb_+0yk@cImf0kP?bqK=2z8Kx@>_8U7LHU4Ww>q1|YLgQHDX;9E71G-VGf_u98#wB8bie2zoTFO2b^B*U%Y^!_^t^jCBUzqecoLEXt{ZqO(KmghEsZ+skRRmQ77zu(m4-c+CS-Xv`w3U%t{{X6>RkYq4pV=lrI&tPMs*eG{X)xTPDTDspeZ$Zt4vT{A=r&xaTRLZ8TFv+EeE#5Rc-Kpkr;$)V?KWRB7WGK3V3H8q%}?a?T)zuvp&Q}lW^+n2iGl{@t<Yu?b{v}{@XhE-0(+8kB#M9DO~tF4~TCgzxClTK+L=r(m)JiXns3?aM-^SjM8Y6=Ai|HevJJlj%iivj+P#~YD4dZ&+Ykk!X0T7wyv0MFMu_eRlRuqn613#hL7?k(#qP7HrsoK=TQVs*ZkP*j7&1Psv>Piz|zvLVqoUGeUsO+vkF!96KLVi)o$QMwk3JxpjNF5Bs_Mxx`da7OWv&*Wj(3FsKYbk&Xtd2kXY#jIyyYS!N1)f3gW8FXLcQGJlku<p02J;W<5nM6UusMP4<LTKI^UGfGPS`1_piHmL*#W~i~`t|WlsjhlD4XQXh%gQF&8sjxMM5%m>#%`s$j$*8ioAYgihby{OaV|Ag_2%|IsPh6HG-XGy+Y~e~N-8&DJ<t58+L^3@S`5^O+g1q$K=W6*eU!6#HpB(}v@ZHHJpNVbj9Opb^F#$xkdKY}^YYNXEVF{{D{}jCPqA|moV$%`3d~VeHOlxVvZfYw3PCJtRQoplWgT=lbRvSUj$r5G`cQ?o)sX!vbPKF1#gUNYugc0N+8Za<dg$(ms6upk&_%L})|EYO7Oo$x+qG+4sX*=Eu7XwL4$dUq%|)9PWF3nt`eE;K<S+$2AJmN_E`P8|v_y7PNjAAkRj4?!twhB?sx<JYRfWB^Gmk{+qf{2to>{4&_E6M4qwc!YPo1^dvd>^HDK%S<w9TL%AC+i>+?3qEvI)|7u`S&mva9%`n)Ud^8S+N;YaUsTBLqgr$apkCt#q=M>EiQdJfi9bjRTvnQPJ4<J)~9ib*($~qqBhW*hvy=IROo=tA{QXBKDoKc&O=!*8^p}9<ypb{GEbC$3MV_H1yZY4efSR#zM{h1&f>crz0lH2&I``#Z*5QG!{^`dhBI0I%}t-m06u-JC^UP`_?xt?8`G%RO%GN1p2VAX4r|STT5j2AUjEhhP_%4N2*}~U?+(RYOwE_HK>l5JCdMn4`{^}6R(41+sNa!!q-ZRj{BDrw<NVHpRFxFer_30RqV+2oK6l?x8S&CSMaS%j}@%zorB_BJ#G!+95#NY2ZV&&mG@$25wsUo(Q%ot(>WDI{K?uoaR-JRvg)Go&!ft;IV1x`RKyYQyT{?_i+}4S#dH$A0!^DHf!T<cty7PWor$M*2abGE2lcP=A+3Jfle@0AmLj0jq<XJS-Av*87LHy;m$kosxcE}|22;-=kFSiCsid>Xx{^6?%1PB->em(Dh+jb4!Q+dnpSz{+>;da0CmSLd0bUnT?fJJAPxECKM-SJvW1?HBTaO)|xSjU@xSOWgcZw;p$HiMHbek{V4fb@s)3DT*h<Bu{4K>Jt?Kr~L2+S<8wIVQlI<!_0j<LQQsyhZv4NIu3N*>2j5?Hgg-FWKi6j89lsH+jW5DMVA{kDE|hu*2srbdE$V7tprRozc=(|Bra;4P(J)`u&KgMw@VC->$kbL_^@Hfp>6$vv>cE@^GcJg)+>wxcKx9pikA4JYW8<;`=Rtyjbx5P#+V=o*%o>T8-Opj8f;C?H8ub;Lz*@<P)Sp>w4Si_YWGz4H3~Da&kUMNw1_P1B9`>{WH+{A0FGBEDx{!LB>Gmh)|m?sta<2aHhDfQ~UM96n4vzMT9T&a<N)#S4gTK{e*t(q_jA++dS`j04rzPKNq}1NFse@(H!&>1>r8Se@LiR<3EiIeE$IuNu&oP4JThyi~RK!{i@6j7MLmaWCW36aI7C32tWqmo4+&daAlYrAJXeU)|hvK76zD5zXuFH~p+G0;>*KH&?CVgmE6nql64HJ`GMdy2jI@KMG<_PTSv<pwDTb$f{PyMb`86haW&T%VC(5GUq#BwdmGYDve&n985gM9L<w_){vWFf5QN(91z0wlvYz{p2rxb>@#*=h#jF8-KgRo(P=NbG+a5WjogkYJ}&OF(($_a0@96~+NqUdB>Y)NI)w5oJuz!btL*KS>?6MRj8UL<^R$@_>Sl>MiYoV@^}L%lviM=`n`6qXy87PuC|KyAa;-h#CX@AHkwyl^3~xchaZ|U8)6JJVEZS(-Q9oyO`M8XB!CJjF4lfSf2~XdEy2fvi3`mT9E=O~Mlg2d_&Xqz2lKFtkb#oQaO*MG_3KK+ta)9}=W8MpP=n-i*5CPn!?8b!Y*6+UH(K+RTUEkq7GSsmgpi^}%JpKKHk6v{I1aS?@5Te$y=<tT@0V3oCq&p9jsRVUMv<~QE#Nf!W3j^llizRf_I1+|(>PnCoc!v|#hAI;rr~1oK!AZCIDM!mtWt=VdD-pqS%m#idr{b3OohlS0$)`CQ3$H33Rd8yAwcYPQeijDs_>DV~IgR`9<)ocPm#=kugqg?B?F=G`Oonk6K7Y7pF#F>lBD%fAN0f9$Ksbemc%rBkV%;ovTzGOiqcO3^7hn+~^&7BSPf)hqI${Y%{lsJV=mf<iDJxkk$NyK1!B{e<&ah)7q~u!@JOC`{8e2<l0s%dXeA=|-V&B|ORdf(aIT6yYh)LxqlrAODzJ8PXuVG$`XHOKKw%piRGRY{(k-b?x4OjmeQ1$n=LiNQhWn-O7E_h9R+@@vt)O8I|CnH9pppHUPPZoXZ`Wy091%8mmgyjnWaWCwlQu?U*{Te0@|2ULN<P0YE>$(PxM9hFWx^qjg6v>WMxoW&=(6NVg?-CnygSW++*Y9Lf#|U<w=1eq2S;Ehc(D%@+-FiK6Po=QB@}I^}<b5LA1nJmtY1^*c@9Q>|M%i&d;Uu0yWTC{c5Y>QQoSqYaRkBXo#HA_EC*E(>k#S|B+itbe)qO2lbX~jTZpO~zsV<;4{ZvJPexs<@UufzmNm1Xj#rZcMsr6K;iuFa?YAINluTf^ycX7SZks}xy`mywz`X(lRW3s@nO;%stovq7bce@<_GOt_CX;;{}1LF_5^|ik2LzjNXV1MO6&BTyWCvplJql$9MI7u`gn3|(E+wf6rYb0e>@lSv3)4d<2eX`p0;ykX)h4b;RW4EJt)(0Msewz89qU;bEvrq=r_{l`zZ>hgidT<lZuY~QN;-CZsJ#mMpqYWzST&gZ9BcFl?H{$I;m2*_8smBl1W@@n4yR7apG`tYi-bu7F0(9*gy){KUdwVOO3B^=@>`fs^z4Bc5ulUX5@xHlv^W6w9_NY40mu57eMu-2r`S1=qJUV8y6aM!%A3u&vO&#9pt;%%Bn#c569{vU<yj;=P&7LQIK(;ZnT9s7WmUJo^T@3fqoJ+c|K_BR#<j=*~*%>^XQU%U*N-AMG#p=-MRIPrj1jX-g`&2Uuw)cMl+$W+k'}, 'build_json_twin.py': {'sha256': '16a8bbf2f5964075806612bd0208b6d706c2202156f779166979b1cff6cc14e5', 'data_b85': 'c-oazO^?$s5WVMD4Cb(oNYh<$L4hD~KwN;!!eLb^%Wa(2OJYa1v)!obe`m%?y1Vp%h?Eb{jA!1=d(P`u%ig=?Mw_KF56}%^Z_V3;G4@3n<z!IMYEv!oR*(6;w+6yN8>pRaVKff1ZQu<!wY9GDIoyV-(HpR)8S>;-2jwB`Wq_?T#s-X&72JLL_I3OUdlfUjpKYzw#)G%L+bXa%1lNasp8WK3r-~Wi2x`;orV<27P>Q@8V6|9~3qH_uQEB&ajlCqg?W_wxp&3}8fggN=ciu@%js=wq{F+>&1veVmDn75}#?zY%QR_wtk)~-9NARGWt_PU%chY$!JgzW^=8{2UWhJKBBuP@K8b;WJm=nshNC2-mOeimNaN8+!MsjbbZ5gnq`Li^ON&ayuv$d5ryOQ;xUc6&zP8@J-hP<`ZP4AGd5?1SILEN-@-osRTjvaUE`fMo9IGog8!R_FKYCk{fz-y+Qv(6WAoTE=HoeG8C891`tq`FGbcv%7Lnfzj>bKmHT@0X3U2_|}vPFDrB0JU|1iwwBP$dKYrRG7muoLbCLq^-v>oK6!(BtkCT?xFl{jhYyuHBCeNz)3r_UfmRHYCrn42MPz(VB=&Nn~Q=h|3h2zOxY-AMsO+J(`^4rIj4w-=#j_K@Hs(>=ksPg=8ea<ybxjZ**-kWdMPzJKNDjI9riFPvkw?>Kw>WB1=2(PgqpVJRo`};>Y|9UNTCVkO&0kOzt!N&AFfyFc~hMq9P-22ueo&Rv>`PeoW<YM5$m6T9~*>1X;)X11g_TUY5psvFLic}G~;}QAR>f-vIHgskuC%q@e;v`R2!v$ocsX+NTvJ'}, 'ci/mind-verify.workflow.yml': {'sha256': '630835e2d9043b0dc25037d989a6efabe59c220dd4d71335260125e31e116bf3', 'data_b85': 'c-n<hU2EGw5PbKq7?hX9jU+n>F6gQ52W`M{p-G-f39_`Zu0Gve?!%7$efOlq4TZJ{4(;ABJF|1D?5IE|RGse0il(1vRZIXAq<paS7|8ipbEovJEATyu;Cwnw&XHtW;oGpu58Cb;sShrH#gz4(OnwYpuKf!~ymnPfb&xbdQdE{DAeq0#0#p9x$>gWrxOhDhk3bugOCvIDg7P7irDv_fmGflWh>C>45f3dZFSK$wPpfu1_;>rOX9RFy8^y5#8uC?})?~Pi8E^t4l%hJVbk_-=Z=~M9SiL7zs){ghLJ`#tt#Dr3{y1F?8@^$~qkK`7Q3y^Q$tGo0forveR<h@V*@SYwl#=SRqa-$4!1TV=>T*acf8Md_k*1c6wto0|48l^%vHUUrmbHyC|H0`PG#n%C2%ntbdVPDhT&=MFdiSZoXW_qu4VK10metPTm_7{IPB=H%yP93H9e7K;A4{ChIWA@wi*$aG&KGAH^S%#4)@1W<dP}xIrFpF9{h<+(;5GjHz9J|FyJvcQxQ?Xv$_wtdr0{!3Z}4KPw1k`G`hK~}@KHl)k4l!J!|OP-icHJKlYL2pBP!5HVYpG#Q`VO}eGHVW%PR4}Fdtl0bPN!ue6Tl;GMoGY==m8+'}, 'tests/test_mind.py': {'sha256': '0a87a175dc21e54d771cfd66753fd77fd61e017d4c8440d6039544a36d355b36', 'data_b85': 'c-rk6X>a2;_Pc)t%K<jh)>52IC!Kl`ph1$h0VbIuNsBJLhCoYn%tqIcQW9e@|9#&hsmr&!Gi^WY025gh-{ZRvlCQoxER{T*i1d)BPb8lgvn+kxqm*7B5f+9#FIXCKQgBr$GR-6@W}JjEXDLZU8u{d|h+;7zSsKs%UhldrSRu0101OFd;fzEaW^l<09?!`{a`vcTKB8et5l4kHp0Ga2W%k5VT&~~CMVj)6gjte^qEBKTJ#a~8LKT^u_X(`bU;0FG9`(uj6=D)epUjwo)ufmfE=(b;r&t<IvKPRU&k6h{l7A?L<cd6Tm^SxexX8#4XIJmYvnXbS5tZ{$Ohrf{!5-2~3FY^0`Gd@!HBUq2h8NreY@RgZA_W|bOaU(}59mXr65g{!iwnu@u^3qH<9n(H4XlwONlH~%lE}|zcXx&uK$OWy^(J#zPeeQ|M95;zM^_*qI<B~U0*N_aA6e7{=F7PYO1Ul5VWnE)C8SJ6fxG~%Dg>EJ;weqXp;5E<)Fb$>0%<<!zkybKK1VC*i6qZtp(PJW?vvkDmi9@eKsmFr5HUQ<31~Lt3diQ~r{GCG6)^~-A_VN_>gIx+0-T?-V&;PoQ<iXN-8-8od^$mZh=Ra%-QN3m7s2`a>+7p~Kt$ghzdZ`S4JU6;rYDTQJ$^Iz?k!{C>*?$77-uK^%`tm(91XsuJ)p@T6)DKDa0Y#X)VLLERxM1CUwge?#HU1-sS_q(dEs+(dIM^8hgx6~7H+upJJaAl{9t)eN*-iok(b5ky)4lp_)Gm$Bpkk-9vu%{gOS7hlt|zF2(t)gNnaHaOe0^LpIk~y*rXJ31R{CCRh$V^6=k5QJL?J$q5!mcHYC{;%v`Y8)83(qa-smGwnyuJVAf!&iI0jl<m6dPOTT9#)vNRg#ZS}_Z4~b#)<SabpfvkkAe;?AxE6K$#@ZJC32;8iPc1U@7668V%Tzfu2=aLd!3C60U9;|#iMT}HJ|&~Er8mU4U;Q{^QDEK4*+5B+!(fE)1QtQktf)UUQ}m3KKL={YV3CiX3=t3_r2t(!0r&wdsUr~*;tMc*<yehq{{ku&#cAk)`6H^bQihz4M-)HPv0DQIM8Y09c!gSW5qtqg_zQ%FAbZr7)j)<>T0mTYRj0JlKdJSvss9M%fBH{KeXi}zX@GT5%5t9SML=rL6Y8R4Oots6PW@*I%sO_l27#5<Xn{Q#I(~CP$73MN1`^+l)hPTKe~H8c#0pCfI@gGTF;k#Jq~_^;pnYwm;}w&<bNdl~1KO#0z|j&k>_hqyF}`6i`kueAB#$}7gC`b?i0+9DwSX_z=t%c~a4P~9MSAE=|Ml?iVBm=)fn+*~HL}4so_219FH;FiJZJK;#vFowm8jJXL}Dg2LQ3$_*1q7XLS;=}hUD~=3^dw$2^$qQtRnf7moup}%|Bh9T~ugmQ1b)AmK3>F<tu>pa^ofFpb&&GW7e+_g_=B$TpXg2SO;wU4dvb^!4{WW?Qh2aH3NE0_=)Hm%f%p#pxXFd2*)gP@R7$X<W7@%Dj_wHNMIHNfnfYdm-T^V(pt;lqefl<x7=S-f&NEb>uLyLqc4aqSRYwxPH|rK^ye&zZS)3(2eC-oVH8=wAtYa~U9V9~Lgle2G+3J@G1YLOZ6*ta;lnu~#3S_MfjdOS^JK!Kh%eSNL#Pajtc2(ub;MKC=Cd5=h#Y)zJ5w-Vh_vMOpeFp((DB*zwF>zPeXS>3OVVncV$jv9ssUW^1sv|xYOh7#QGbobVAbXEE=HgywzaPZbjs9j94LXIFu)m(UcW(I>D~ag9b|b<Eu6+QaL&kBVJijn7ZX6uS)GnLxxj5C)2zD2GZvyG)_weihbGAOH_FKrR#@8x#j{AE_@(Z)fN4uNKxC^kQ%G9Wh`Ccc+UZ*<)AbqJ=$`e|+JCfeg;s$=K0@TugnCbAS<!@h&ocsAg4%&dgIRZD9%d2{XRl{ELd=|Jb?@m^U4oCv^t>r*zt^)94o!*)6DVZGi(m3{{NRMKYPl=C`9+fJ=xX{8KY5Jsw*%c1)Xb-vGS61e9(6mQb{N3BMYcr?#IGf(;7ndXtG9|OTi(h<SIQPy-xj|CRQ8!vwuGzkVYvo=5l>rqunOPGT4I~?HgAZ>hXUjrTlzA0It2BJsqVWq<ZfNSs!l*JW+i8gsExJdFBPkrVy>G!4P05C<j`1Fffo9z4D!Y4(e^wKa9eWvf?%|BU!^9fBLLL@^dr1|B|quD05Zf!!1{@9P0vdS!qV-wRBP4?u*FavhEoWGF>f*01hZCHSxNonhmyq(&Og#1>sT~P*eNaJg*F1Ui}?tmE6i4l#<xU^My$=$-9pk}BS{qZLg;FevWHRydOg7<RDG(9+k$J8XY92_RCl?yk+ovfp{)fEZ+`R6&u-q|cxG!yJaOeI&SH}{H$+=%s2UO!o2f3%yC$Bl<l3@e>8SYg4J5c@M0i>z<Upf1po?NjA){dD2R&0@YAO)T^lv7YgNCvpq3<p)e!RT(27|#7J=hltmcRV%>hAvX=AItxAkZj-!WR8jO9{Q#U|kZVcGVfUDy(R_j=hBlLaD+_Clqy9++VQnQmCq%t5Ixfb=&`Rs&XvGZ5KGCn(^^yFg8=10}$TmX#6MX-_VPVEG7RW-wbxpTQ+$TS*b`%EgNnB|0?@JDmyxU{mq+`Z{L15V3QC;zwVv>A!jV00VKAFsFhm<G9#5HEAH6V9~yA`@Ue)G=~CSR`MRx&g+_l-D{-}fF<!7iOR6~|*xUSoh^qD0pSzrQGyIAwLr(*nuuY?j9k!u_gusYCm(hm;+f}3Zhb8~A#1zn@gzT^4Zm^0wD6ETJISXeze9XZ{iggT1t{42G{9&<<mZ*28Rn43GFTzJqCNTI!aXXY6Vj!kfdn2^7v!MlIQAK5vD~E3sVzbB4*<aYfS+#freZrOqm9Qe5trs8!8+iW72GZ~*ITTKcN0!MwxZGg(5E~wNV0Li6C~Gr_IjhXWI~u#AmLBN1y=nEJ)5%B8!H~Sh&7FvL%B$B{f=1xEID9-fKJku@y`z(rVISOtr4M>0OL(<6s?8FH%yKx!@TgPIDhd`pLRMaht=d){k`Y~(gK+bQLcjWCm>X(2d|F_!%fC6>F_LV?9W!+wKL7(6wS34T81G>?8^Q|G6zEgwz0IaMaaon!+J^*(cb8}HY_)-U*?2HR3zp<u@@O~SemcARiCo-X{cyj;o7r?ra35EynaIKSlkADbpSR;^ZBuS;x3rakk%5i<eEa_5m-G8O4{{ZYvxjkOdmm<ucVXO2uljsV#gYWf2Bntg=VclZA2z%5n;5?X_W}2x3UFDOOE5y+Zr)ohcR%bD1;M+QHvytR0jbb-V+;Dlddfw`ZD-$5)f{N+V+}i|N(d<l--T;zt_>JDuwcs#c9}k=*>f5^^7;NrU{jU4RRSyG8EfL1;!xsY4^(iBoN=7(=G&GZ0{o~YW^vtsrQs~Yr2acZYsjg8ca8spHN!gy;NNH0??}bmk_18lAr3Id;9roe`Ck&(fQX8@gry~mJ>1)k0i_4}_G$umMbZH5lGyNSmBLF_ZLqGC%!Q*sUw{fAt=oM<Fr6r<t|sjxv<NRJE%?gfJqKMg=@_l=QJIqncg3FMsw0(ka$4)1O)y@4Owv9rL3+R-kqLduVJ<p!j!rhf>jJIcDbU7yZldZlajyGVr+vg%ANXOZgKxK&XBXF(exggc<``%-d8-b=(Czf?J?qZCdD~>tV2FqMG{UZj_ZX&e_Uz9Mg*&A^+R+C<t?co;#ZOCgc%D%klu+6)JE}Lj!_xwH;n3h!eJ!DTE3YGbG*G>Zp!^uRHZWOdTimDadUB1Xmjto4F6`j7HyO}VCbZhn=<k5c+V5sO3)duGt-qM~b>~`QpFo2F64Ezpn#3l>1MZ2nTOYUHl-W}ND^0>3x8jevfVum6o5ZwjwPnXO%a4XJVg$xr=zsKcJq%8@a4ueowSXYoBX|2s&_9l<zHVGcPP!{()0$aA&2YOPb2lGP*;8+n*q1sMvYANoX^9C4w}g|tnCnawL#w$*5~^T#O+?jvy8518^?9L;>!7aY0JcZYbH8{gbT`-PTXB5nH1}EaS&O(;Ic;^4y2*Ce>h0wZzuaA3(DkznsvYIl#HhbeXn)|A#_EazhaoV*C|=ms#z6mfk)ulxd&$LkQ%_7u5TIcP0p4h#L6AV84gzYNroN1UqYjWV$&@JOr^jyZzvP~xXa'}}


def load_seed():
    with open(os.path.join(HERE, "seed.yaml"), encoding="utf-8") as f:
        return parse_simple_yaml(f.read())


def ledger_entry_hash(entry):
    body = {k: v for k, v in entry.items() if k != "entry_hash"}
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def seed_ledger(seed):
    return [json.loads(line) for line in seed["seed_ledger"]]


def check(source_root):
    seed = load_seed()
    bad = 0
    prev = GENESIS
    for idx, e in enumerate(seed_ledger(seed), 1):
        if e.get("seq") != idx or e.get("prev_hash") != prev \
                or ledger_entry_hash(e) != e.get("entry_hash"):
            print(f"LEDGER CHAIN BROKEN at entry {idx} ({e.get('id')})")
            bad += 1
        prev = e.get("entry_hash")
    if seed.get("ledger_head") != prev:
        print("LEDGER HEAD mismatch vs embedded history")
        bad += 1
    for rec in seed["seed_records"]:
        src = rec["source"]
        path = os.path.join(source_root, src["path"])
        if not os.path.isfile(path):
            print(f"MISSING {rec['id']}: {src['path']} (under {source_root})")
            bad += 1
            continue
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
        if digest != src["sha256"]:
            print(f"DRIFT {rec['id']}: seed={src['sha256'][:12]} actual={digest[:12]}")
            bad += 1
        else:
            print(f"OK {rec['id']}")
    print("seed check:", "PASS" if bad == 0 else f"{bad} corrupted/missing")
    return bad


def _q(v):
    return json.dumps(v, ensure_ascii=False)


def _inline(v):
    if v is None:
        return "null"
    if isinstance(v, list):
        return "[" + ", ".join(_inline(x) if not isinstance(x, str) else x for x in v) + "]"
    return str(v)


def serialize_record(rec):
    """Deterministic record YAML; byte-identical for embedded records."""
    lines = [f"id: {rec['id']}", f"kind: {rec['kind']}",
             f"title: {_q(rec['title'])}", f"status: {rec['status']}"]
    if "summary" in rec:
        lines.append(f"summary: {_q(rec['summary'])}")
    lines.append("source:")
    for k in ("repo", "path", "commit", "sha256", "url"):
        if k in rec["source"]:
            lines.append(f"  {k}: {_q(rec['source'][k])}")
    vn = rec.get("variation_notes", [])
    if vn:
        lines.append("variation_notes:")
        for item in vn:
            first = True
            for k in ("noted", "against", "resolution"):
                if k in item:
                    lines.append(("  - " if first else "    ") + f"{k}: {_q(item[k])}")
                    first = False
    else:
        lines.append("variation_notes: []")
    lines.append(f"supersedes: {_inline(rec.get('supersedes', []))}")
    sb = rec.get("superseded_by")
    lines.append(f"superseded_by: {sb if sb else 'null'}")
    evo = rec["evolution"]
    lines += ["evolution:", f"  step: {evo['step']}", f"  change: {evo['change']}",
              f"  reason: {_q(evo['reason'])}", f"  actor: {_q(evo['actor'])}",
              f"  date: {_q(evo['date'])}", f"  ledger_ref: {_q(evo['ledger_ref'])}"]
    ver = rec["verifier"]
    lines += ["verifier:", f"  method: {ver['method']}",
              f"  last_verified: {_q(ver['last_verified'])}",
              f"  result: {ver['result']}"]
    if "next_due" in ver:
        lines.append(f"  next_due: {_q(ver['next_due'])}")
    if "tags" in rec:
        lines.append(f"tags: {_inline(rec['tags'])}")
    if "updated" in rec:
        lines.append(f"updated: {_q(rec['updated'])}")
    if "owner" in rec:
        lines.append(f"owner: {_q(rec['owner'])}")
    return "\n".join(lines) + "\n"


def serialize_index(snap, seed_sha, seed_py_sha, ledger_entries, ledger_head):
    lines = ["# Clean mind index — single entry point. Sites/agents read this URL.",
             "# YAML is the mind: settled official copies only, pointers never copies.",
             "mind:",
             f"  name: {_q(snap['name'])}",
             f"  schema_version: {snap['schema_version']}",
             f"  created: {_q(snap['created'])}",
             f"  home_repo: {_q(snap['home_repo'])}",
             f"  status: {_q(snap['status'])}",
             "seed:",
             '  path: "mind/seed/seed.yaml"',
             f"  sha256: {_q(seed_sha)}",
             '  regenerator: "mind/seed/seed.py"',
             f"  regenerator_sha256: {_q(seed_py_sha)}",
             '  redundancy: "seed directory mirrored; any mirror seed regrows the mind"',
             "sections:"]
    for section, ids in snap["sections"].items():
        lines.append(f"  {section}:")
        lines.append(f"    records: {_inline(ids)}")
    lines += ["verifiers:",
              '  script: "mind/verify.py"',
              '  ci_template: "mind/ci/mind-verify.workflow.yml"',
              "  ci_status: manual-template-not-installed",
              '  behavior: "manual verifier with workflow template; NOT self-actuating until installed at .github/workflows/mind-verify.yml; report only, never auto-repair"',
              "ledger:",
              '  path: "mind/ledger/ledger.jsonl"',
              '  rule: "append-only hash-chained evolutionary steps; amend never delete; update checkpoint on every append"',
              f"  entries: {ledger_entries}",
              f"  head_hash: {_q(ledger_head)}"]
    return "\n".join(lines) + "\n"


def regrow(dest, source_root, date, force=False):
    dest = os.path.abspath(dest)
    live = os.path.abspath(LIVE_MIND)
    if dest == live or dest.startswith(live + os.sep) or live.startswith(dest + os.sep):
        print(f"REFUSED: {dest} is/contains the live mind path {live}; "
              "regrow only into a fresh directory, never in place")
        return 2
    if os.path.isdir(dest) and os.listdir(dest) and not force:
        print(f"REFUSED: target {dest} is not empty; regrow requires a fresh "
              "directory (or explicit --force-overwrite for a named non-live target)")
        return 2
    if os.path.exists(dest) and not os.path.isdir(dest):
        print(f"REFUSED: target {dest} exists and is not a directory")
        return 2
    bad = check(source_root)
    if bad:
        print("REFUSED: official copies missing/drifted or seed ledger broken; "
              "not regrowing a candidate that cannot verify")
        return 1
    seed = load_seed()
    for rel, spec in TEMPLATES.items():
        raw = zlib.decompress(base64.b85decode(spec["data_b85"]))
        if hashlib.sha256(raw).hexdigest() != spec["sha256"]:
            print(f"REFUSED: embedded template {rel} hash mismatch")
            return 1
        path = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(raw)
    os.makedirs(os.path.join(dest, "records"), exist_ok=True)
    os.makedirs(os.path.join(dest, "ledger"), exist_ok=True)
    os.makedirs(os.path.join(dest, "seed"), exist_ok=True)
    for rec in seed["seed_records"]:
        with open(os.path.join(dest, "records", rec["id"] + ".yaml"), "w",
                  encoding="utf-8") as f:
            f.write(serialize_record(rec))
    ledger = seed_ledger(seed)
    entry = {"seq": len(ledger) + 1, "id": f"LEDGER-{len(ledger) + 1:04d}",
             "date": date, "change": "regrow",
             "reason": "mind regrown from seed into fresh directory; "
                       "full history preserved, candidate must verify before cutover",
             "actor": "seed.py",
             "records": [r["id"] for r in seed["seed_records"]],
             "prev_hash": ledger[-1]["entry_hash"]}
    entry["entry_hash"] = ledger_entry_hash(entry)
    ledger.append(entry)
    with open(os.path.join(dest, "ledger", "ledger.jsonl"), "w", encoding="utf-8") as f:
        for e in ledger:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    seed_yaml_bytes = open(os.path.join(HERE, "seed.yaml"), "rb").read()
    seed_py_bytes = open(os.path.abspath(__file__), "rb").read()
    with open(os.path.join(dest, "seed", "seed.yaml"), "wb") as f:
        f.write(seed_yaml_bytes)
    with open(os.path.join(dest, "seed", "seed.py"), "wb") as f:
        f.write(seed_py_bytes)
    index_text = serialize_index(seed["index_snapshot"],
                                 hashlib.sha256(seed_yaml_bytes).hexdigest(),
                                 hashlib.sha256(seed_py_bytes).hexdigest(),
                                 len(ledger), ledger[-1]["entry_hash"])
    with open(os.path.join(dest, "index.yaml"), "w", encoding="utf-8") as f:
        f.write(index_text)
    # JSON twin, same format as build_json_twin.py
    index = parse_simple_yaml(index_text)
    twin = {"generated_from": "mind/index.yaml", "index": index,
            "records": {r["id"]: r for r in sorted(seed["seed_records"],
                                                   key=lambda r: r["id"])}}
    with open(os.path.join(dest, "index.json"), "w", encoding="utf-8") as f:
        json.dump(twin, f, indent=1, sort_keys=True)
        f.write("\n")
    print(f"regrown complete mind in {dest}: {len(seed['seed_records'])} records, "
          f"{len(ledger)} ledger entries (history + regrow), index/schema/verifier/"
          "twin/README/CI template/seed restored")
    print(f"next: python3 {os.path.join(dest, 'verify.py')} --mind {dest} "
          f"--root {source_root} --require-git")
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    source_root = DEFAULT_SOURCE_ROOT
    if "--source-root" in argv:
        source_root = os.path.abspath(argv[argv.index("--source-root") + 1])
    if "--check" in argv:
        return 1 if check(source_root) else 0
    if "--regrow" in argv:
        dest = argv[argv.index("--regrow") + 1]
        date = datetime.date.today().isoformat()
        if "--date" in argv:
            date = argv[argv.index("--date") + 1]
            try:
                datetime.date.fromisoformat(date)
            except ValueError:
                print(f"bad --date {date!r}")
                return 2
        return regrow(dest, source_root, date, force="--force-overwrite" in argv)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
