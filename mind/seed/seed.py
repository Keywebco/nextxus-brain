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
TEMPLATES = {'README.md': {'sha256': 'ec41a43e57c39d3513ab8a51a1d7584e79c5a8be621771f4f8b3b03bcf2883ca', 'data_b85': 'c-nnh+j1L6l6|kQs2D#iC;|;#ERTcqdO|}{W6qG2g0j4^PeP%)0F>G2YFBj=f+r?opY{Vb_6z4r_GD&Nqd{ut!4?5lXXW+e$!vb3f8JPqQCrjK8`o6&pa1p0y0KrnFMXUXgK^D#i?5Zsd9Gt=Rx4juQ~mP!%kO3{Ud~>8SLnCFtUA5&LErhc4f<3^Tl%J&*}c_k)7e7b`c7|cSlddMrtyvHo6gngd^G#0_cj(vee;d}kIi0p8yB_x;$jz-BK3T5YuA`s|L2>VYh9VnEKRh!b`Ox~8V#A<2BJ(^dWhDOd%NHG+Rn;gP3OZ@UGnw#l?~<u=PSK26$Er$ZJ}?ynwhfeP3M}mez3u<oDGrB*#}?uo%4+edmTI5#&czK>D#^DnW&eR9tn19Dod(B4}G=W_D~U$f9kiUx$u?!Qozr!ihQZ@@3MDwr<OK4JVwv3TV2DS|7Q0)yDa_uC=OHd@y>*5=9_wd#!qd1?3Ae<OjD9?`w+;+cea9=r1MnoHm1`%%NJI975rA*+j@tSz9~5Vt%)7fQn15rmo|u7ar$=)?}l;%PoHbo>B`%v;cYx$!!4pa8HMO^ILEnhMy`a@e2W`9S0Wc+<j&SLq{Aoli7e2A1#r0XVQm`sJ3bvpn-a4PehJ6!`P!P4_Knr}85Ws<*jMDFLjReqb)Bl+y(PW3J)P}4N*R2X0KiLyzLH-`_FbDDQtm~epFQKtA$BnE*)#po2hNa{3$dFb>h{6Zee(2!366gx|G+e*wT^v@WI}0hzC=su1}jCXU#(o}kk$N4G7sNE5QR7WNJ@~LzOBf4IerM~itB-%EcB-apIqEn%2p&0T!~DjvPuaCgGow2U4|-7QQrtm&Q^)uOS1U`B?S^cpMZFW!i42-(!-KB(BF#*&B%;grF7NbgKhm3dDU&E5VPGn_$zMA%h%uiqtF)~*C72U8WBQDD`}XkgR_H^0iw2mCOCb{X_qU#>f4$V3PtERCeWxt-6D{$$dtFk0cedl!-k8EE$^WX{iDsAONv4Tq5DJhrn<850aUScJB)_q-5j3ms6bZ|Pw|hf9H;aUX88hchsk7F@(Aa`pmNle1C&CoilK2s>Q}b5^r-z(+7@<>EHpJxtlFn|u}h#k$Novy<)DtzLw!sB_}H1QkD7s%1iOx0!f34LhZxQe88oMAYkf5Jpe5aHIYV^c)Mg2tVZvp8LY%TS@wXoMQ^8PVI$u$!*QCTRjI3qy^9I=yJLGzn1cfLIGX9dXH*an~y}3qkE3;=W?p(KlcXmG9uWG;3o!z!Ic?pIuD1YXqn=iPma}<u@orG|O?NDJ-O9vU0dZ?V5tF)t|i(-u%`{g{}7`Y$LSjl~{-_{E~8Gff*%A6P}9>M<BJ0R%^iJ?wX*{z54z?F;xAMWODA2;)ejI8?FQXx}Yq|!$;mmV?Sn!PS-<F+iM?|kF89&vmad6HVNqZVvj9d+&d3f5W2b+R)^fbYonmrwc_5ECG3t2N<0IscO3y4;v%jjU^1+f+lP%enIb)FOIJoDV-%pO^e3qF`Byz(t|oY#}A%i6nVJLhfuA9Kk1JtlQd|L2tA9WMg;84eoS>`XeW>h1Y^z2fyn!r0vyefG?6kh1$2BG!eo3rNsk?Y)LhmN+((=63G?%G+!jKks1XfY%YfxBXgTjvCz-~LJ{afeNQ^wdg404c7&K77snlR2l)`pM699Mnp-<gp-4Ii#aYs@4ekM%Amt44RDB6m=(fSObKOGSQ^ZxGt;HwOt@dbXO3n0w5wqAEN=ND>5t$DD0Z}0tQ0Vsn>rZ#r_#H54Zio&=P0&)11j@p#nWwnPr;)$}{~&fq;IiXKQa_o?3F-yhG+QEdsns3zxI*U!lZ=22$*Uwna*m^Z%)8{2p8WOW``hai(N{vp#!`WkW=OwLl5ni~Y%11vFXsn<nZ&ND-IBGTcHW}D^X=z|Nz+4ZA*vTw2V9Wb;lVD>>HnX(e`e7)FEnvK4%BJN_Zh-H6Qziu0^W)2Xcoc3n2UV=HTvdrw{y)PjI7o4jYh19(V@c-&*lIMbOBwdEm9QO`H~pF3<f4M7(dUyf|~U3!8E1DuKItyGaa?Rc!DH@Ql*VTNz2*;5LC(+$s;|<U^wra`^N7YE)o>wzP0$rHvN{Mx2*e$AUX%A2sZXLGc6cF6eyld<rYCwjyEUWI+*R&z+yCW=~XC=M1BY!g8db3+zwC_U5)%lo&m0BtsxMD=tI-JdK;(0LlnA5OL0WE0;57FME@pEfEY*VM^Qe_?+J@g%_T?=n&*RUIMNeTFcek7gD8YJgY;l%!khwrlJw)g*oQg`p@6}bSqG|#i6w3rI~0vP8huH)3=CzT$SsL&2?FvE#c;!%xAsf<o<t!j6g?)9!h=H3&h=t8OW~T~js<kNAJUDv6OyW;WZc7JQkjYb&IJFd!q>rd`{ch|y!<Rf(Ns`)h3H@c+v^F<991=BO`P+C^MnmKS)+JG+7a=1s=O0HQ|aS0$zCb$mzfBO3jCmDw4)nQCD#s4LWq(2)H85_<Ee_`Ne+GFU&CX|j6z5J4yX%O!`>wxd+hmCljuIgB+E`<utu)x$>P)PFPC>$@2)Q2&OTh-E)<$xVz-=@CM70KWbp*;6GGt;u(^(rZ3o8^<<3q$O$MGSc4>zZjQhTmDNPjMQIs278ZgN*m?@ibb1t51@Gy<L3InGNL>=juo&dy!;E#ic%uZ&Bj7;z~O?i|Rh5Go@n;CLRiU5hX@1$heU*%r7Jm0)y>(;r0LoNcETdtz9u17#%H8Ax7^Z>dTaEz>G^gW=5pO)blp}n{|I{+N67-->`xMe6z3~ptSAhQbCywT66>QM<yGgl+pCgPqwTfq4{Ywv3qtZ(1{e85o#LiHEd{nRh@o3;hPE$^fLDodPv`~1~-W`?XQk;7iWbWbyF?b?<;ANBdgu&5|X_c=1bUl3ng44N!>Fjkr5G4DI9YUU=7!2)9kwF><XWU>!3SSReCsz*6W_<uH9m!xA^D1TvGn5IQf0LM*Ro~L9~sY`>}&NRaWu*0Yq0}D7yt)2`(w^-7qAu&}#T{YoVkDVLhn+IMBKGPwJb7{XP+({yVEI5pZ2<j;Vhy{!3jwcyTO-4#|AYTJ(I?s8>e5$5x292BpdV(4bOgMuWkKofh+?<a{E*{F{S14oDf8ae$<tpCQ02bkCLg(gBf8d!Yl{=zwKw3&POHLE52A@Uy+X5-v2K(@tPA>!^7ko^<(ViCoT^i5O@@i%q=OfHaW^j)<ls~{)ZsSGUsooItAeko#hpm7+L%Qra5-b$zEzuzcI{~uvBM<2Ob8f%nT;V!v`f+gl64ATQ8qsQUq!-r-Pe8}BkqkA-e?l<RIz<GDu_HmLaYSTN%CO>52r@PQH*_S-bYZUm$mC2SHavAgYe{sTT1d4to)Ak&Gs%`=K6p$gC^S&7!$iWwRf>E<KYxY|j216X#*TgW>H0c{32`Aq6)KU&jS>4eT4E-W#bk%~1btm+%Tk;e3ly0%#CAHwR=gD()5Z-ToOg1W)5}&hZfs1HvGJ-*n;zLD@su>4m_{Q~p&vV7#6gt^JSO^sFH%V$g46;Bwt%4AUA}pHb2&{kbgBk+n?UM_bPq;??q?}td7clAx_E!{;rjCDOOF4UKEQGA#Ko@+FX_So9H-3Vr&%F&bOoC{9U@8Ha^`qiESb9>7|*c5ORB1`#jmaV$kUi)`!EruBATQz9W9i8IaN<8AZ;7bipJxB6qj2aYMl3NF)t;p8b}#T^3*2KgwoN(i3Zk9Ljs1S(`?b1TuQt>bHK#@M7vDOV2O-E8GmJ-rzSNnd$mgKYq<vpif-K$hf*A50Af<U3MeNY>>4%hv*)}Y6f30R@O48^ee!|;mCtv@K0IK?ug^vv<H3P~G+B&_{8YwSa`Q<Bn7%>tN9=`w(LxK~2ec#>v&Qh4F0i!oiJb0-3Iz(8K3WM&N)M`Lv7dYF$n+5{6n}P9X|hP+>!YGEg=KR}4HZq<N%Ij&;gxFa&MERFWw)Uq58Qqj11S4^c%(+<nG;IBN$X7{IvHK4TOM>vYF!6LdqAHWDS!54vCcZ87GV%Pr6%|}iBI0kcu(YIo~%tn1;ssSX~+a^R%tV%_}xQHE2)%`)NSr8)gXVEmwhK~b|A6zQUe(&bZFuOH=sMqFQ)pYN?V^aT|V%zE0k-wKLm#jMUGvqMoon-iG6IDm!HuajE|jfb?UMiLwHr8-(i^io#$c`hjs6Hj(~7B@(On;elu{_gZ8$Vt9|o|h0F(B(8QF9_6a|0sA~$BA#mXLJ@koReZ|Oq@zvJ^j$t1%8I2Y>r5;C=ciMLXY6w4J&AYqHk3Svi>x_4||LTT>i9f8s@WA|C_z_>qI57(zj`)G>`f-uAm3$Zk5k*DS57IOPeq(s;Ou)>Q3QK-{G@$Z35Z;?&sNhA(jIx3UxkY-*$&}pCy2vdlm1qrWXwV!^Qgs^=LKm~_bT2Q`^!uZQWhyDoav7Pq+{grZ4Mg#Z5+R`nU#Q(f^zSzK^T!(!*;!EqzAp4zw^}7xjedyf9but=dHNpW@D4&xs^ix&C%lxt0HFJn-l>kyc$G!<90B<>?EB$1!DRiuuEeovzfUF|zo{HZ_f+3Qb6y}{3;Lu=ANZGv%q|~8xXeQ`D<lFXWs<QSz>k6jzuKRr)*w(*Cqzj=g256uMWTE@tx(cHO(4Rrbx){Q5-pOA?Wm;hU0uh+%3I$gnbNHC{X9#nfjRr!=@LzfBg(~=9J4MNs?3T9oYZQVxLzdinh-?^x<yX$rjF(f!LL2+YW&I3Uk2z2y<9%g|NQU&p;c&RG>p_=TM3iP`0UGJ<j<%{1V(a!W_ZKn)0AG5b3sK!mck_aF_G~K_Ykt3a`fq_$}f-8E#K-#e;A+-BVPcM=ZTClp7=8fZqkb{(nK1GNP4Y*>rKGPTFPyfimAs)oJQQoo0OXuM{~YX7YD}0)ORK)=km{N^fwm55{Q>P`O|=u@)-OlAMW%wucz{d7TSLQa`k+*JfYnb;+B`86duLd=m;kB=*!d)!T9%AQ{f4V?^m`eU;VKviehn~{}gIUuDSXeiRv_GbY2HR#_Jbm`FtUG-;H1G@r(gLOt!9oHTs7G1!aqW1oZ+>=G9C>)e%VzX2*G@9(zKjH4zL|lYy9qSME!m>9@jwP01q+|2@aQ*s`56@|>nuM}r^J`b&th%B`v!E-&=0-HlY1%5Cr+nH!I`=;ta$AmyJKo66)W+mrU3WcBC_v7=lrxq=WD{6{kYtsjOG<@Km+C!V~5RfqQ-N3TMO3_W^t!5d0~x{Iqq{U4QI;Di'}, 'schema/record.schema.yaml': {'sha256': 'aaebc78a081cdf6f5acf8173bcad3914ce92ed534120beda0a0179ddfd6713e1', 'data_b85': 'c-oCu+iu)85PkPo5Su*J(mDy!09_XWjK(O?CMn>)v|Vf$TxoX2gd$~<T3fjQ{fK^HzochKUDmNTh+%*d#TjzWoH@gNB(A8it`xqgsFvctfBqGPCTT>iOquo5>peNItPxL79*Li<2~HM45N5l$?#x9e{_MMXCu=S0)(7EbP=4FZ1(qp{O()1~tt-fji`TD(-3k>Ja9C*TsTA+26P`jQ99_4{r5T@z&^3gCOj~1UWC-Mp=VelhQU?CmIJ+k!O+gtPYASc+){eGV<gIQ4&OR4^UcAAsZSblj5h@aeH6EcTgS~c6*0pp(dDy(8B2YO$xf}fg;io_sCt^G$KMRoyRf>bZN5TiW(UghSsOuJ^VYpz`BG!d?`$ztx$1ZUD5>L9_z3lzG2cCz1N^F94d!Y77xK_sz&O^%&2)t~Iz>ivOoJ2zKwex{$JkTDY0+il$P(csRy@zp|LK@`v6SA^Zg#xmZb=sz}Uh2Wvwn*b-+*oCh6%lO2)f$@oSf_T%jHa~j^U=RYawu|m#h^={@KnI)BWHerlR9N~W9AoP_BYU5UgUqRPV=SAKRn5Q$XBP2XP=`b;|E)&%R($C^s)qA)<>R=&}9R1Sr1$`M!rfeBW_=uCw)o2rtKn%*%<ufDH|c|efpN^*4>NJ*nqcLjS|HB8G@l(0IIuzK_G1)6EHSiA96}Z0`7pAV(F-{5x6SD`np!AE?>!K-@jOmiyM3I40J2&h9jQ+O5F`@3VUYgHr%#8-*CC~+luJ<L0m+?-Pe-1MBZe+U44B1<n!a%7<r=%*JH9j7mbz$RaTb>U22_sSyNtA(v4+$E|d{F1w<+;-lM*I+tZD<n}J{Dc;*!UHy!N7^Use*yVmJ@Mz&!lOMD2frL=M{osvAg=79W=m1L-u5B)?RZrL_k6;QDpx`G%-b01ff9Nd=cCno${P~C)1s4c!4n)SXESj#NzD@ZJ(X(r?j+450R2N@jc*Fe;$BtHhlXUhgxN#}A^ezCk<Zzj$zN7A->;PqJF56}_C)qseVG&_p=?YUUcO03JGl4l3fJusAw#vNH^@O>&1iwA2|A(|+zv6W$i1CFNc4oVdJ@=oAUY;Z$le4v1X^0;&MW;HmNj<jY4;a$1CMM(F=nkV};=urUz%s>JbNMURye5Tn52FHA)WFinpzA-xY=!a%nOVk*Dynotb(sJjlYAB3BhaX5=O`)=YN=qNsLp?=KwK@!GN{c3#Q<(u@Vi~NZX?ZNv1nZ%<Zwf7KIBn5L5AiPH0lcl1_tCO7Q3t48jS)-JAs5KV2I9b0Vk?#QeauBHw~;TbbnCMHI@%AHevrGn<&>t|hE2XDMtfuEJ_AnroW_jZxq1L*x<<{GL-`!3t^Rt(O^EjEO8P2G`H#<>LijmaWKZXFTnC3rgXJ}H>CyDP8j*|r`anZpU%vYJ@+xO3g}@)`dvDz@z$NJVW%Mu}?HF%)fwH)>Oea4VJ2K=^X83>cTznvBee^c1Ip!`Aly9N2X@dq@{PO#6Z+Rxw#*G4{!I;TcbRFpxZ#?i4`*XVVrYy~QwZbLsbeO0}meG130@`_hca}{95t^MuFPzz-3jMrL>n|@CEahl{TzjdWa%eUBBYFp7%E!+W@uN_IV?`Bj%POFO95h5v>H5m!bjf|j@YNfNjbsaDpXd|cdi{X7fm<Eo<N!g!cvJC4Home^7NDcZj+0on9!|<WuP!fMy}6v%<Ijt1`iYRCMwKqt??B&mxKSp~6-o>aqT?jPeC$;IV(V;;ih~^U&yfep`@C0m3|rj5xw)D=_R_Ox7Npxzn4SC&Tsdd{'}, 'verify.py': {'sha256': 'a5cb8b8f13e651b7b2ca111635a294e9547ac28e9e07b318ba99bba9ce44beb7', 'data_b85': 'c-p-^{de2Ak-z(|K-gYQZuDWh>As$_&OX1yyGgrA_MB|*_Oz-VB~mum6saXC+p6mO+iyMq5CBO@&g<R2zD6d2nZaPbFc^Tpdp2B`#c-Bn!#KMWt4(#2XMa5MJnwIDkt~w95R1GJ)lDqsX&h!^nPkyGe5#@}nTb40Hv@4Mukxbm;~yiD#dpvrj*_Yz935T!^!elai_h;qeh{BNUwr=Qlkfq4Tvj3tXK@;g#QTd6KVAGF?i9BBq`DEIxX+8*MVj9qRq=9_hE*)Wif|9-$q@hTQ;*F+H5_b~=|Ft=_*s;3y6A`VY8_Tdb}iOfm83`24fNNrl2RmDS%qmDM+kUu4OrK+p#oM~C;+mUZH~%(83XN1p>8Qwaj{IwGRZR$W|4^EWe%VVKobFf#E)0Q)w;YHmh+o9TBk8E<@HTGzb%CyW*e~xlXP9gB7OjdiBmQFauv^kA9E2U;dPdmNg0fe`eM$YlMG=0eDVGVab1MVWmt?v70${Y5HP>V3;dBLVHv}ZD!hjOpQZWy_DG0w9;P9_N7BVIT*1$1y-Jfga^*JOVB0VP=0tH;0snANK;6~lUoKyNzI@XI7(Bscl0u7g19MXLR{%4PUIKxOb()GIp65j*aKy`S1agzZTZ9f%Q}y8WZ|kJsCrIIDg@nf0dRYQ^{}v}1=B8Sg!}u;w*GR=+eiLTb@lc7$U>Sp;M)luCT&~k9KmwCUtiq~_i%dKh3#2n##xU4weuK!vQ~(#^ED8$|!LUoDdsXCj&@P+DBWSY9hXCP5lsDlj?uk{BA;ahSa+y@(#Yz7rexSL|@(TV1lpsj`60r1v%tC;S&EuOqjpCvw)<w#=<B}mW7(&oP3}=7(8X%}9C|4l0{i=v#5V|U+S;ZLvsQ@Vza}=I@U6D#!lp&NgXcmZ4S#c*2DVX{hKfejf8&T!dk*5f{Y6ARzUrtOP(JaGTpe7U~+Mq=mH9V6t`%=7qC)OZkfQRH3pe$k-Mn8&I)y+tp1OxGLu}DE&MVbJGBWi}kBREj<82AR}WeJ4L);NF+6b#7+*;4$ThZ*vD7K3V4@f_6Zr66ry6-fpI{OQBrF0bBw_wMpd|HpS9Y6%UcjDj$fG{?0tf!1Hg#k7bQz=$$W?_dnT7_e^8zSsb<C7F(zQ!i0@)}ZPj$#FT<KcnevqhKHoRGbH-e3b&RVCY~1a*(75_&P`2DCrMioIrEXmX!PyjfljA15i(uP@qbHti*9N*o4b;NWWGano)R7%@}o0@Ynzd&DJUh9tnS*gB1jAxQRizu~(pA_iz&DX_zbxDFy3MZE!dY3_w@$bpg*tK*Vq2bTG(zsAfN0zWM(0s{ai<d<AM!#CKB?GSGq~!+{Vx`B{#00&|&XU~E$Hmrox*^jQCJ(m`bAfEPurr|btz4;lo?-GO)$15bf1!y>*1Vq*9gWw;oE1Ob&BF#`x-R|)&D9{vD;{J`Qj&!I<>k!_YxM81&2d`=vEj?4vVxCR4*Lr3yZGFkY-SsJ73NTQgeV^*Na1^tJ~d@1^UHo$$fI^r9H1e~^4YEnw-%1r^6WHPXCk$_#f4$(D{Fg~CWLwltGp`!jZ-rUEtc|HVHsUFs4KP=`q3Cb`zErvS;v$0x%l_R%oKqv#`$0bZmf(pI>6ztt=aY2i(sSDZCATFZ~3I{Q20h~ysWJvK8@p2YN5wRF2vK$g)hjN@OtpF3qNP%pkTKMuUDTn06O8{_PkfYkj(F9TrK=>6F0HgeRNwVE%3<Ue?^5V_=%OSfW?Jb7YJxB-$zUoLymrHb@uF~dcCx;$P+<;ZcLCkVgRs0F+3n2usE|1Wy|5S$8;67vs#leb<Ab{L4+E<K|CiF80@ZaDA`uS=C1kiu*j`;Bn%_W$PSKPif&Gfe=XCzz`jM<KoC87{vS)n5@<F8+^l2yqP92s&4!nU6Hwah_-^AdFpIJ%yJ|C@ucg5T(p{{fATjyPbu{3OoB)+5dJdcw;W5SAoiiofGKn0@e>_!}Us@)Dju9{u&*hd10ynmv$BY*Ik@LqFKN%U;oXUeRwrT7<=h8f?G?EG-lacKQk85R4`r=p#{6$Y@4Qe4`q(Vz>UUrexGk)yN>Q*;^7kY9)PS4deCOix1x`u7bs?h<y+|WD(J-Tnh~aCa#dbP&A>tbaq$M_m`jFew2J>FHYTKo|<Ktt@+nHF?(HIe){Q$&)f?gBesY@Ml0&X&K`fRGg9_Ag3j;WKsV@7!~^tfAaj1<{r$s#^~V?e|DHVWkHh{yPWt~ok^lB5U;W+-jy}D;XzMnH7GZxe*?#@v5u3gK`2PL7&pTVbIH8tTmp^`NZ3k2^=INk6c|LUh#;$KJK3}$V{UzGIc<jUfpUMBn#@}Clxcu}ES>&B~;w$m>3qbw)<JFt#UoU@V&LuQe=$7%{Dyh=gmg{njVL8ikzAjKjT%qyq!Xlv%dkVHj3aSn<tiLeIXaS%D8f>g=8xaISKTYBab)RU=?=yJ!s77*i`5!;MySjXH;ArF!x==nIeZGAE;}6K>A1^+?MIMbkHob!-OEnu{b_fIhi=2gqgGRDNvtXFBb&^I?G+9%$+td!lx^o%W4hC3Ul|%ghDXn1v%;f0k2x1=y(tZX~E{h^B{L6<qM6WPHSa4xKR1#<wL996C<&%F0Q5M9sSuUI0!FcZmurNzjen3x>1wI4;@<y5zShj%^sSzza3XHc5>Tv`PZB=dL63wgOj87&Q{d<4->e)YEZ6BWkk(P)MZd15ot{wHVaeFr&ot;dc6^{l+7)n@FCC2Lhv3DHQ7$KS)S-izq{+!&&AkD+5^zQ=wJ|<2I%}~4NUgB{b8s%#Uxca}XbBx%SHAM3ZlV(XbdhDd6bv;;GA4mgtRu#b);N67@Z1NhGmN~6gnhf)fJp*Hc!DR+q5#NY2j2w{2y8+nxw$_K!2UgnUOOwRA@#(04I)Sw@tw;gcF>20nJ=N%%P`K`pG?T26N!DJH)|ov+AZir|8ZM!ZN8*^5pRj=AR)(Y@Zr{t+DcOPlv5@i@K0sjYG_Q&^*`h_5mT^lL);wyZdV<x*%mf97VE6mq{t`V05O>Ya5ZfvlR^XKOCm9ZSii^XB36SDvvT*W57FL)?;-v{=qGhOJ7Oe9NG&6Ea9b-eHk4+lm8Be4Y1NrQU`MQ9GTlO0o=n1e8c<>!^k=kIMkJgbcC_n(ufvI2&Y++?kjQzJ}d#~r|JP9<g`w~e54(oj&EO?3Jq1W|l69Tl^y|BsibAW%;3d5YZv9i}IJy|ry6%LVlPUO^5{%Tq#xN4uGSMn=Z?#Stbu=+=Q&#NRi0SB>j8CRGFiNtI}ZI-lJ$5nzo>99mVc;74Ad)6;kpq713wn2Z+$5F11=Dx(WsZ7}+JbEw1K??}<V6_^~aNVXee7Mx>2~;frndg|hMFGf{5NKj*7QtMC^Mut3>M3#>7rRCLE9F>V$+M1N<>SM0ODuEDT!J;8qugcJ!9a0_{zY0!5-BZ539Kx_dt@}`^<vD15>E%^3Ra8M!H2cnsckB~Un(+3(Dg8*m^@PEbC-`Z%pxhx3SONf21|zwJ<_dU80xoW;D6_uY&3UCwvKB^G^2n9Z9kw2L|^?Jq>R=RUSOe?ef~|H9X@o~XUqRS%47v*?bd0PfH0!~of#Y;#w&gCxm!<<5`;$51S>h5&yxv@Ea^xb-}+5^Nf5`-9vV+@9Q+g99S)e@1}t1;$!l<=awO}L4g>ZgDN1A?<21R%Z(y7V4QGfRFhU07aL@4~CK&AX?7Y2O2h+LV*@O&s{IFtGQPZHHK4OkfzEgAKHHR@iosg02d-XubwAZ567me_M2gK|nS0uT2)Y<|}hHl{S-t1iC;DBzd^AY0y26GIb!J9S>abt#*^<Nj}9KoL!uT>m`7Tab5KWMPP;Q{_fxxR)Lk~p)i2jUnScuegt$pgat*^Y=M7QD)7V;~IE4do4HDP?NPvv@Af0-H5)%CU%wL(HY?<oU?|rTpjb1FxshwhTL|;w7%x9vg3Ps;881^|4W}=0{DA_JfVy*+bPno60agRLZ*0tdduMAQd`4H!x^-k1zKMv(|T*`r97IcdpzL8wWU~((mXlX}qP-1sZm@Iw%ygHpImC)(-#MW@LOj!Psn<d|)$I7~I&#>7v3HN3es|rHEE;Lk?&K<cNV2x8i?GPK#)v^ew3jM*g>>U&`nH;Hx0`_V<Q#x{h=C#DxsIs$*dCNZf_#IzA@aU{NYDj7ML)i!W&0qwFityc}E?`FiD_f?BKJXBJgBe+lvDiKMwA5N{f*O(McDa!gdyPIPM4fm+onB4eNkMXtq*HVw`WEU!9|bg>9KcKJUB`UtNgSgbU;wo~fWkStd%4Q5$chGgv85u>}cO2eK_o7WC>`{aeV-a|hy{A>>0q+2SxO|s*%4R7vxY{Mh`A9?H!-+YK`?((n=TSX{rkHrqV+vZ8*Ly=}9I+a}E;s8fqIC4Fi!2k3*S`zx~+=yNeTg2-an6(3?AjNf+iXfDT*kaMlS~00T5he3#2Wqd%S3u)koa*FCh_dKeD_{nu^B3h5)4~3oowG2I-*LiB#b+{WE<Hm_vZT%(ScyTk;WWS>gGG@qlQPF`{;)FhgAxb|>XDHz{2RIg8f6DQ9**3@uXmVz`YDN=<<SPU;uc(s6<$yy6;5!}0JH7YU_2HX+D%fa&1k(`l|I4*2IWOH#mbd)BpkORL8!tiFUoV@>tSAM<ONvHQm%`58kX}UIVZZUnUOnj1Kzmt3ELpfa3|6C*43i_XNY<SH}ON1T!Tdbg_Wbu!-z5zQ{4LVxrjv8W5DuW7F9K;gvyF?2rFb4LIv`9u8@ha6pI~84Kq2i7=VUHz6?a<w0#Hke8{Wsa<Kl+>?!(GV6*VHL@4NqDlegp%q`NU9EJp|MIH%^4}wW~8I{L?Xd-q%e*E-Afa?s$i(CIDG;?WbOpe_1_BjirpvpOcmt}3Nizq>hoR<R}_~6$($z(TALb1(+YM7MJ(Z}9FH~k94ux2vvm*&N$nJPxYbn=Gkr9f9u)Z@qpwCGJWPCI8q!9H{_GM~J$<9LQ9e-(jS>`w7u)~C56VMsDvKH!89jdTmN!(5B48WvZP?jDgDnCjxv;6`|J<rDYhdy0f|O7VPf9alc?r|sI9fY!F1rTtYEe<#tC88-`~p_*f$WD78wfmbt0wcv>c^M~|57joX7id|ROMS09ormRO|N?fKUk(}CcAEG)4fA^*V3IUAa8OBaNqNlPU$NSAoQ#09Pv@0f+`?aegck}eG0lI`#nG{(^qf;ggRn>NSm##A8p@~4NZBtn#(xWdi>@qn^fs2)$UD(-JC$v%tlxDQooHtp?Q>Q6sX_(#8-!1FthFrGpGb&zh?A=C$>8vl<##0-tF?$oEPi-^!PZ&Uw!TJ;g7Xg|sVDC7Z%1?u6gm+J%g}I<Iy$}e`(9s=AkQ5ySpF<|r09Cyw3;8g117^!&h+e%eBMFKgK-6pjlAvuds={jkqKCo6Z=w66@V7CU%i|<E4!~Xoo+YFU-s~&m-%$0qL?M#JGF%MIWiesN#RwsKw)UNW<xHvGNRE<<8S0>~Dfwzs?J$wq!a$91X1j3A9uJj96VS3Mde~?FBuFf{RGfm}#43aU%Z-GJM46l3&YYL$M|JTe6-}yQNdOtNl8R0Y@hm)9<%xJkCoiH$??B3v$aM)g7GI|gT)6FY$hi*Gbjb3l18Km`a)zLp$bS+an{HY!k|cJLxFC1}Hqsk~3;%F2QTm})G0euqV@8C#82ZhDI0?u#@_81{Z|_48bX2V|<DNVM$gPHH@wl0fFcsfoz>a7}w$lM?k9H+>Y!jxb-%KbQ!H^7vP~{6!Hyd6L9P7dSmz|6yG17vYV6vn*(IK@hWVKl!nb&_Fh}Wrn2HnbU<LoIq*;>%-C`6O#rU7fKbxB&6$uvX|IivUF2{z8C=>~Jhip`EhmQ+`9#v_OV$1T--Y7nqPDi5Rt4eyY1%DhW$bI-%N;i)W?Btg@A6<nz(190f;18rvO!v)aj1tu@$qYW+{R7^MJ(+v(Kx){<S#_I9}a?E}Wf}}1>zr8m)RRwB36|JJ@;YpXQ5A0>JicvZKzD_F4y3HhSe5`ry$paoeVMNEC=Up)XpUV$1RKg5MFcSH#TIKZR85;E`f`+Nb>ga(gO0YsmTxQo*&Vyo|`C|`SV-(PT4gb#sd9d1`nreC;dx}I{9Q}REzaPCxZ<k)r!&QZupL|`d)|E^WVKxjNod5B}%0&1w6=9ZO4?c6-%ZC*nl4>U1JRYdmvudO81Qfo;XczVS#OQZ+;OId+`6w5?KqOdzzGu9L4cMUH_v~5pi2O5?{&S$8iw4wS17oy@PG)(N-+Q>oS2H(~38wA=9W<6b+?KOs%BDG2>V1Ce_1rXI0n4liP_<?Ls2p2nmpFw0zd=B&2Q#Aq{vXTk)Up;k;!A&7UI#mKUAVl4r46)GvC2BT&GLK9ftE3DrOdI4#VCYUypZi|=m1jn$6Tq{%3P9s7(n>XMZma{;RAxofau^~c5y3~`<kAhfm6lb`iNm2h;u@R{U((<>xhz$D>Oi1EQjsHR&_hZKRN#PaoM8>MF0XFTbY<-4YkIl&Q!Fb<HiO;eqaWW#>%L!)2?gHxysv4&@E)XMLQYa+HRPS7ZVwSVFP}kmisM^28CtuXoOgpwv(mHrrSkVr|QpL3Uri>*mSE&b3Wy(y0D3kZ~hGb_20kmzj;H^?}#`yK9-G-?P_K&hTq2nZZ%QCD>U0_^XSB<38ON?*h(T(KpS#O&s&02=AVjC?=mx|*gPySo^<UY-DPqdE?x(SLxM_aSpgWW_Oa*$tAw-Bp6mu!o=|dw%IAP`DtrK?-FjIr&mzbpZoGak)q#RX@k=Yu<wC;fZ*}_SyhhU=#ey8U1E&$mL$P<UAjrcStni;p8X@f1V&ht*?#x-S&TH(Lkd{S}@%q6Ko(E!dW9Di^hb(TIQ^;T&)AxX`7EFH!<4m-&rW<*O2kgC;LW2io<-jS8aRpa)Ei7P44A4cqhzmR&Ra)nN<*>F7iuL8JmG^WyMzbCoxy26fXcu8FLGn!RPMXRYO9azZ%q_zBv`m*UK<h^SPjZ_&x*NJLC49MQghK=@@Qk$z&k#~(3ql*pjd4&#@sBzbwk}fdu>+gwrkhS?FZAYSkUdml$s({fJm5JvnO5JzR1L_*bg$`<EM7O%s|X+nV-<;#DM!5O0S&=?Aje`pQiD2bF1Z<{_LE4IJdmb#ZlFQagURvW%X$Gu9&43be#$^4uLe-4=x?j;V(1Yoy}`iak~w^jh1K+`lL*@6P}0R`PvbPi1C;t){_$XNJmQVmF6w|s4j=6G^G(<x*aLTAEc~xuh%~>Ci+PCWYvYHY6{DVEE5RYf&0R8c<6xI?x$9x!zc_K|pdvJE)snlz(hyWZi77xEdU^mp32{6+J)1lZ1_QKHl)%4BatQmZTO(RhN1hP@S@%Ae0T(Dbh0X<sI{O@r-&7=1d^lB03H+O?T9u>WkS|KXAq`1}ABVK~R!gj*Tw<BCgxXG&QDF_k+{G@uF~dn5yBB8|S>!GMvZHTMHkcH$_BZ)5o{}+`@SPZ)de$c6HJxSK79sl+SZ-qINNEgLJe`fe(%A_#M^9(T>2y6xfLh8(Gu<qZXit{a`++47&nsqf6Y!?#i+PO+qjDCaiyKwqVXZ`+=t1^|Nri5mj{fb%r?=wG)w}OLOZw@6%=s4juqp_;t0z6*GCY3Rnff%10Zm(n0ibscRej}Zs-0y5PPnNmYl^LmmCFvfe8U=0C&SUn8~bLNhJnypz*o9}!d5p4UnA2Nf3*-m*@rJh4?+Rh`39M=YD!-l;{2A6d>tkmk^sVBXOzPxJu-dMl~%{qzb#h?wo|Iwh?mKxCb`QJw=wHHiGAlxCj({J2<qFp6+l*99<>)faNE4&2V%e6yg#R9m)BRh9IE2v@Ro8PQyj^JvuHXiq!K=u4&vA~zRS(nwLah76~01?j__6YZAP$+#g1U%8Aq_dqSc;V-FoY{zPhIw(bfdC1huUrQArvgAfO|26j$wPgGcECXQc{V>~=kIf(L$28-ZAT1rfH>e4_hx;zGQ_Kmt6P1a^##%<K<tSSdt%_eC2h<vu88nmB!>@iezYttEgx8O;#PZ(*1Y`DuUiF5jC}s_8s5y=3p#D!w#!Y#Z=tgVPA6WDZGl!`-ySYog9;#v2k?*8pK%3TdBwJKIc?$eU0PXjxC6s@|}x${I8pH&j8GwZNQX(;3LhB(>(3)m5r&feKxld#Meic4-D6Gf+{6LHZnop;o+ibQrl#PN|C^Iujrm(X<*3eeYkxW-t!hX23JH8GQX48HBK`rV@(E4y{vKqT-!J(`X$xErrI~ZYbb24@{!bO6Fd^(qN`@Kb@g$3g$7tanxF4l+-sd%8OgNG0GzM7L5FcGuMtIT6jLJ5n$;P>1?)(u}*B0hym2GqLKo7zD8y*T_8h9(O6M~S=t_r68o#Ydp<?4X0u(@HLvWcZ_#;8gVnM{_cg1mhRz(-@<horykgGHXA^UDvq`744^$hM7Ef*WEJIjcgvIsUIa&${2>-@PS3KKNZps1vjmI02I(ny$aFEx>C(459kO0ruTh~d^V6Z8-#CxgE`AV*Hc?lTR)0!u968Pifs6J|v$kV=rupTm|V~E0JVtR~_-HN&ni}xB$g4`ko``ic#VaR7j>Fz9!H=&g{ZKuN+ms*X5Gg=+_OdfWffW;w9XYH7fBL`uUtow3I#?@X2A+#syiFlh8KzIR0y?F=S*LYz7=t$^B&vGa8Oz8)Wyy4m$esDQ9Z_qAz8xH*zP7evKY8NF1R`vSsc&0Sa=`^TU`*~h9(K-{Zz#&Q*;WYM4<)s*7dFY+5a@<{4E=z=|sjPZ8cVn#=7$!<@hTW#%2T((}340snN8L{6E~H9QA8uQxH2_WHM!*>!LaQy8)0cN%(ae<;>7x}t-L*T+te{(y?7rMnY;6R`b|c4(S_adhjPFBh+H$KL#h^yEZ?mGtaf@B&GWY@u4uQ^h)rlJoIl9B(#Hf`ViI}41xQ@&obtr8-wD)CXIefe`P%}#BWmM2CpWj(MY*yM*ncU934WrT?LRz{ZjJ8b3N0;>)jAPu9#T1Oc&?b+#2*V`N5ZO^J*%YwV3)Ye8t7`sHy@Nlk>->%S03=Es=rWl0#Ci$2lOr!_we?axwRE#(w?p6Xsy9GsvqL`KE72OcF8qIK5~T2ATe`z!Tk}UY>+!ia<c;jtJUE|32#gN1@n{04fYZsh@u@c+QGJicjxFG*Z0tVovMTDX+pYZ3S;o2VJd2@DKtrqc(A7r7zC)CUnvPf>DED@s*Yn|TB_uk80+Fny-z|DH+fgwMHTxGRH}g-e+bA!U<w}bwd<Yr}RBMl^Hlw3<N?MuKSv+J!@T#x7bz)xODc8nUNlu`S94m$$h`O~<=MiKl&C#*f3bCgq7XWsWD4_<AJ*|WCpt~gr%J+a(Y;o~w$!<D%yp#D{TG4U;bYd6A)<wLI`tftadCHPY_UCkdnYso0J-dW&TmdX$oo_7^$MSLOQqp4MGc_P2<hr^MTZ5oSQI|ef#X6f)X~wt44vsxA<d9LFjeqVnrp+N~D555gc;7t^Pu)uF7B<s)_!=~A-2}QEAa0#{d~8kp@5H6L;F)81>&k9*U|eVXhkVyG1RCb;(Grq<hcp?^vP#laCX3{i;{)-!^#W`Qh<Ocm^QLQLcL{teV!i`Ru0EQ><rl8YG@6gvj{7v~4KzolP6k*>d;J6_bJszhR^0nkgFBh^2=>mD0o1HJz_px?adsOq8xa=@NXJ*pfV?H!*!ih(^Ksd_=EYcnvsg9OFh)mfxzZ3rYx)QxM#nlc&}q}SsXh@FPNk8f?vAzUnNJN>-w|UNpj&eG##_$T<Iz9$%udU<&%9)VJdLS3&O)r)(12PB18O9%+U@U7bZypGLwrP#Sg0WteXkp{&8@!8UEN_$_BW1{`L&N~@U1Z}%W-P#G9Ih$gB$D_ti#&cB)1)wki{0{7Hih_MZ-frJC_o+2l>T^*Ka>wiTCe5y}$VU`t7Le3jRG_L2{T;%B@CpDL6ec8Z+kYFktP&Jg$d%Jdv389V+Vh#DOaT-<lI1POXGrM>axP9lk!<G<MR!`e=Q6wcR^Z@(CUpzO4cL7@z3lj#~}YR=jXZj>;yz;c7MM`n<LkA#tq?L9*+>oRMkIZnp})Oz!vt3bH6l#l6<UJ#!s`lgESiR;1;)r$a|v#Mf~a(?urJ!$#lM<4ZYVz-lmL4-;CtcJZZ-&UPI4C)ttz%FLb7Z*y?h)y7zU(M=+%&Pv`&=KBVYUQL%#Te<t-jqo+5o<&|y?3*0@`JZ!VR)MyiS69e>JN$rZa`5sWMu1m^)%Bj8zF_~w3hkIkrCP6?Ik1%K|FM!vvG0%w)f^X>&(N0~_+HqD^R0q)kmq1Ww4)SD+F2)*G{n{jB=PCc&>$S6TM4H+2F-OXuRYo#TKTdz^L7^d>=02flh<b>Ox#F-$L3r2*fzbB31x=_`?8*{<e=<+P;!i?)&$;C_HTS^t=uWdI$dqw8mf<6YuZL_SAW`vwK);!luH(M8occovPH+Z7-Pc;=E92R9UraN1MU!inRHV1%L&z1H*dd@^#eo!Ns2r}Rt5(vnwki;PtLIF&`-TTM9sEF?wZcR(R5=L;br|1qWgTEM*Qg^3ENFA8Yxd>bbr`2IADaF224k?!QqQ^#;21n;XJ2DqhzrFy%BiXo5_v?xWQrTJ`U6$=o`uiHgJ_w@8US>X_d+B&`xgW9Mv)29IUeHLs#@MKKx1*tE$R5G5NbMVxSKy+7~ga3IDb2_8w~hr!Di|dZSK_N{zz3Tc=rYxcjRfdn~VAYxJwU1h&3hr>V7)6FOx#9;M`v@o8|twFNva>N|G&)*SOQWAp{MgV)w9u4)|(vRMtow2BM9|6hr&tEn`4nFL|tG1J?;#laYIbF-!40IkFqTQ!O1X^dgYo^kL(><E?UMm6_{PE+Z!aAj#5g&k9TT;Al(+!6A4YHnziBjL|FHlb)&t0!h{n_1SH&PROh`*eY_&C}){TsKSXQPev=%Ff%Hbp}6-G$w9T)}KAnF$yL$<qmgG*jxDOpl~C7sfV|q;n*AIi^JWQJuFIS>LnJfx%sHH3c*^VHC|rq`W_H{w)7moKQ|yT_W3A+wK!>9QD$8ysUhia`kgnmfNm+ov-h|y2Pg-)OSvz4!45ql?E+Q+*O^=dXB)r!a&PN|FLwQacL-9)YJfr2x$xAtuReM8@n6I>sKNp!sqBb`%mE_g6r{Td(`gLmkZ2vyrP#rqBexpN!Iz4uRpUr#%Bd?sUf}(mcrHk~;3QKYGYt;9$yo+knkpS^*<T0?p5iv}^NBULRP0ovAW1$f&{%l&!66C9A*}6gH;S`x0gs<$CYe*XcVA53>2&!@-+P#O{M6zgijm1M?$YOvHV$Tg{!>IZ*ZGK&u7?Vz@DNXvw?cH?a>r$Nhcg<tQ~B~!BE-G@wDtCkwj1XR!EkT82=A>$F-giQc8+5HE5@KbnRUjbV<cqcTN6A0Ea)0rOKt)IJ&Alu!tz0{!c0|k5K1`_vag6q<|m{rrO4j>iq4lXuO+f43J+5^4wiH>D(02F)}BVF{{*P&6Re^92&?q5);<R7#HUSGg%4d<Kz1@>BueTiV(Q7FFLz2YRu%X$LcJ_s0Eio54wceJ&2JYndHBb!R3dMrV!y5{fJwwOn7#FK1WS@^NtJEJn+_d&7<X>6L)Um)yt#WHr#wQs^%Q5KDasOldX7GkYt%@pfqOEA)s_F$aUxgeQ0YlWnM+%d*yE$?Q)!ePhf@#YDXc7{7?z?Q(DTD{0-z=9tW8{+@_gXkrX3kqCc5oLQ+2YVWiwyZt=lDV^JJ<H&*^@$j#Isn)T^&^b`$~+_*5~@ziL@}vOrjU;B%uh@p#a!#(a)4gS>}TiZ|MG{8m8^4%(8Z&!U(3fpm=lKU2SNM?#KfsE0Ci#^D_0F;7?61LKeQ_LaTtLzjNXV83vndSb|^6FDV~QLb{RhD7p#soA>$$=C20BdPM5f9m`6_J(u&WVPAFdE&~2_2JjO8&JkKzxe~*J3b@3(@=JZj8>FEJ$_k@gD9~=IjJ@~OQ-x=*#0SYN<h#P*LX9IMrGVdq6+ybrr^PixCl$;9HnXM@k3d{7CfrjHv0+!x1hkt2vD5`z15}CkLFfD6N;|6ebnW*?x{o7zvefO$NTQ$-47$Y)UED7Ul~+@8Xf-g;_3r-xVPMBC;T5TK7AVLlMMJh7g-!l-aMgCGV=G&;pK|Pt}D&LBx_#WpiD_!+(9?eV2EK~n0QLHO6o8#C4Wwij*j5rl<J<RQ!)wDDV_|PPNnwaDIn0=%BS-};CufUZnW#v'}, 'build_json_twin.py': {'sha256': '16a8bbf2f5964075806612bd0208b6d706c2202156f779166979b1cff6cc14e5', 'data_b85': 'c-oazO^?$s5WVMD4Cb(oNYh<$L4hD~KwN;!!eLb^%Wa(2OJYa1v)!obe`m%?y1Vp%h?Eb{jA!1=d(P`u%ig=?Mw_KF56}%^Z_V3;G4@3n<z!IMYEv!oR*(6;w+6yN8>pRaVKff1ZQu<!wY9GDIoyV-(HpR)8S>;-2jwB`Wq_?T#s-X&72JLL_I3OUdlfUjpKYzw#)G%L+bXa%1lNasp8WK3r-~Wi2x`;orV<27P>Q@8V6|9~3qH_uQEB&ajlCqg?W_wxp&3}8fggN=ciu@%js=wq{F+>&1veVmDn75}#?zY%QR_wtk)~-9NARGWt_PU%chY$!JgzW^=8{2UWhJKBBuP@K8b;WJm=nshNC2-mOeimNaN8+!MsjbbZ5gnq`Li^ON&ayuv$d5ryOQ;xUc6&zP8@J-hP<`ZP4AGd5?1SILEN-@-osRTjvaUE`fMo9IGog8!R_FKYCk{fz-y+Qv(6WAoTE=HoeG8C891`tq`FGbcv%7Lnfzj>bKmHT@0X3U2_|}vPFDrB0JU|1iwwBP$dKYrRG7muoLbCLq^-v>oK6!(BtkCT?xFl{jhYyuHBCeNz)3r_UfmRHYCrn42MPz(VB=&Nn~Q=h|3h2zOxY-AMsO+J(`^4rIj4w-=#j_K@Hs(>=ksPg=8ea<ybxjZ**-kWdMPzJKNDjI9riFPvkw?>Kw>WB1=2(PgqpVJRo`};>Y|9UNTCVkO&0kOzt!N&AFfyFc~hMq9P-22ueo&Rv>`PeoW<YM5$m6T9~*>1X;)X11g_TUY5psvFLic}G~;}QAR>f-vIHgskuC%q@e;v`R2!v$ocsX+NTvJ'}, 'ci/mind-verify.workflow.yml': {'sha256': '9d79330cccd309b2869fd3af7c693574d70a09b98e3f57cb8f757c36665035bf', 'data_b85': 'c-oCq+iu%141Ld65a~;Lk=?XK2jpqleOTH7Yx^_|g(B0jR#|c-Dyjc|l+~s|fo_8V*%FTrdB`IxTbx0wZ6(&|b={Agos9sxXw0q0`-p+ko=+q-VFo|P30xi=jE`VktTZ)oS#F%atBu=)a)+ttTQmMOaE0a-juZ~6!73We5CO__2{4|%fpa+EXF4AJcFT~$nK%P|v_T|fTt-V#7)e~~5DJ7{$f!gZ19DQSNIM%!&Zh2Mq_^v{M+CrzWz4oafEr0PqQZ`k;TT{KI&CdhLb<lpR4$EMLg(EYt+WbZ-~@|U1!#02=lgATJ9PL{Vg!63^i~?+zZ&QBf1T5oU}8D=5QC6jHF}L<e_IbLoq>wpfT+XO0vaNgSC(FG9tXe*y>gb&Qo$vb->~1{Qn~UaY1v9`^N?~0Wqyg1<CAkSJrUFMqL(daa!^v+?LvpZ3t1N&&QsA!rvAbtps58nJM!MHz**Dt!cEdPkTeFX7s|Sx8fQ-j6PAzG>3R^tW9K{#ANNsv6fBl^j}_P2;D6P4#be2x{!8A#pkc|Wci~&DQ}&QzPYfeZW(zQBBW2x(P@zFWE~MguSKe)2(J5MpR#PH?N(aR*@*qO4Bh!lYXtW1kFR!lWiv?VMzy3Ib&zio(CCs}Hj8u04wwDe%^sNqIX#d&qDYqNQBiqs=Uy37m9`1g@yzinm75egrTcKxXIhIUpTNqkO4*q$q6DZxMHPgfUuZi@=lIHUUEj-Wg5T05pJ;KHO@@Bp$;DZC}2$Ye!g<ZQio0#S`Uy>)cu!Uw&8{P3ig%8=B*>LDXq4X`oD27zg)?hH<g|)HOiqRj{t(UI'}, 'tests/test_mind.py': {'sha256': '2c8596e2232a157c7dcd29c76c4648c06359edf09f6781add71e96ea9b114bcb', 'data_b85': 'c-rk7X>Z#`_Pc(?bONl&ttiXR(Nu+j8n(MJHckrLExJ$zVnmKC*1W<YZ3{vE`@Z*PcuCaNB-?)20I|g3%)8H-(X($33zZ#CgZNO!4=i2e^CW)W<D6d|G2wYK%|+}<mP?f@HcK*=&n5FhDPk4{u|HrpxgQ2omc-#=(Cb|lxyXYg)(b{V3UAJQ2{U9Sav3hzG?U_9!F&WGlwy|h<}wm}mS)L=j1gVGmj-bxedZ-m6y$vtO8-t~Y#yjQ$rgPEnB`NSDJlIvJG(?kLDXk+p#WPJ%yJv1Fws*Y_NU1cz)2SjzOzhzD1uBX_8?)}VgSQ=!hSlve9In#e9i<@sq}(b;4wcCcX6TuHRxT-yDWJmo<_)x%%ua+oJ@}gF~AUP25<pAfcKC}cupb`7n0c%A+X%X=a>fdS}jEu6)HC*v7b+GZZt6fD9L=)n=Sxf;LA7<JP{HfZGnL3q>|YKNX+{7$be=rKU>(Kl<OiMm8xY<#ELk`kr$v<c_8zQIg02w)M|DfdJO-SOX^qj*CoZL3$&765T!|$ljK3kefEb+;yz0hC}&>eK?tA46g2Beg<}i&lglWb1tAEdBn0f{^4&Q*fpvpa<nsXtF&2@u);)`<!cWU}5s>TJw%vRG_S`*te|2?v3xN2`<JU*tci!~%tJy0dUmw35e*ans@A>Tc_d<$S^5wC3dF&6r<2|5B0}W!3VQvlk45_h8){I(&V!!r!JzvgPR>YPUf#rFR{>eK~t34utWq`QmcF>vz|KW>B^CFXOQsilopWJ2zT7-P6z6OzmcPB^3Lt8_XFh6G5K!5QPA7*6(mHRM_eXGC9EGr2k#k)Runw7~kF?4~Rt{W!7@Vz#<ILX;v!luHze-vP9>_L%nf@9{TjnSF`>Kb8@VJ4}JD_#7N1TkUjGftMG*O`w28bru#8wEJi^fWk&#FI7V$HU`S&e5@R^omb_t1+$_go*H#720Et^uh~_J|X(`j0H0m0_$0jTK2>?+)s-j^uZvWP{!6&C|UD=V*<flkTaxp#F7~}c_2cEVuQ+ysRGpGjVAbjQ-ds`igjGquu<Y0u>jxrifff=vmYSTJd@HwTk5lQ!s2$n5=rx40HG(7CkB{)asfgvvshW&b<>3hp%qLYL`x86A_xnNY$t3yG4y))^eaiyHNnK%KuHBdLxkWA{y;WTzNn|rj95OpYAyiD$4{CFP*E0urCTmU0YFJ{7zr5!;P%S0YYRXsmc^;*f%#*uk|Og!?PHFw`NXak!iq@TONa?-B|zW<Fe0BIFuKV-`BlBrOX3{N8L-ZHsee}KpQ!%`<bV1-<^xIIX4Q*p%SR+2wZ|!6wrY~W;4uScErYBEV5Bu(Vh@InUxMLJfGiV62YRdmF__CIKe&TPY3RYwGUi~+9OwvQ{poz*eKOKX$0X;>yoB!nb{5>>XaO1?K=KVje8N!tqkIxk8cK+U4<ZbFz9%r$0zO=!Bi#bPtpJ4Y)6gmXb@1<S=mb#&rNlHOV8a&<Ik&=xSq3N`lkC2P{EQ$up?r`b76bTh7DBWOg9q>jh?EMFr_N$OXmvvrP~_drgo_H$EQIW>;0rLHFPKG@2J-?}L19xU9X2D8Ls?Vdq3jD~izerBwrthQMoQ@gI2nL6=EW45Dq#_aNU38AltmPpzydL^1QaMtd)DKu;Z9v%(e&|7Wb0j}5yp-IQFjE}nE_)0ULUmq;@MzLSnz3Uj_{-Drh!zY&P{B}Ja%%zh6J`kVZ!$YESY?8QjsY#t~VE_=Ox%`ss2)?n94ewREIN+q>wGJu&W*+UDV|!a&d^>Y$9bH7|{ay%-s?jy91*R)WiVcgs%v$)*99lxRj!l4ON5iE&NDB;Yq8mkV+xdE0Mq?1Og#SAzda|t&-M2gC7;}a&aS06BTG1+%_>0SC}*jqI1`$fQnO`SAGr_qVfh%xEls>Gv85t07FPV;jVC0l29plH7#qhgw+I$fwo1KD~$8j0b>s19}nyiDqcoY>HBiI>>fb@n<oXNVZSAwinf7Bfezoo2fH-|BYO}RvKl19Pc$80Twh(lJM^`lY?7qWI>+p&<661E24BG8UZwU*^ey#QU`#~A*t&}m(8Q+pbyUXMhTPay0p=_hXIO;423_i2FKjx<>YPeAwQ1m-v9`iSuI?{q>WZ_fZfGTKyOvCib&Y2%MM-Q=<dgJtHtcVdldgcVdUo^2Ach`|+uH)B=`aA0DWi4VHlPu5tHm+Xw^BxhG}`E%h40#byz1DymO|lxz%w1{oh(W6I@~*s7SPJ79f;JBY16>LOhVm;-nhUL=d{`)vC3w4fK|^~-F^H>vm*(;v<?#}WF_-o(ldNvd7)~!D?APID5dDC+vGuX@8fq1$_%JhPIPuPb&JF8)>1PJ%iG<M0Sm;hB`KF8J5L_tE~-p5kVVwe7+`(VrMS?5CYdq?L<J8^2k?uqS)^dQw3W5U>>)LILpTGd6wh$ysYtCBL4Bs%uyzHrTf5fPvJo;PIc-Gta^I@`rDT;Tmb4c^i%ZMPWZ18wG_?N-<cpJ|?Rg&7ZOQ3Nf+6R=jCD}Q1<<JRkMQ(O_K6xe$Pga^>L<Q6J+CAPL$}>ft;XkKFQ{4!#}EcX*<i2^W{t4YN&Ur#LWCC1KcXe;Skx%Yl!oy_5sTWzd<4-IW~*i6TcL#jlbPCENE&V=iQ|?X?<Og^E0jz40+~V8r;4yCxF&hpUK>QU(KU^%x!q!F!NYgIIcKNu-oJD74kY$Ij)FEu=gke#mTRg;48^9aOZ`m5^G>b}3x<x8zkyx}?&vca7ZE!k5C?o&EHPvh>^q>jb#+YzqM7~8<Z@6`He&qk#reN3uASj<c*GC(T?Obbe!IN6y?A%a4|Wi!pFm-YeoIn9@6}LO1WB$s2Ui7*y6f0mh#-_QytG15i^cr~Yp;Z=s<|46^<EyVY*po0jGHcS#EJ3AcsS8htOF3<_-OJ!(!Zt`cN{qTCwnp6L2t?QAxH|v8fw{S`~O$jS5n#0@$(liUw!xb`=OY6Ao_LB{7*S!4h<kPMMS0CGLUJh)LC)Iw!VAYe7Wv`eBD&VQlr1Dm3ohS$p#In`Y3B}^8+Hv)|+0pId5n9jw*wuflZjE(Z&v2Q^Gu8gpLpC&|$l3l>D&bUxt_*dK6FmRoo4`xT8~*9Xa#n(z{Q=M)GwGW|9zoRsOJ8Zyv@N-s~Tk97CBP;1$PxYp#ibm{#tM@Yc=-3B-W%izro=+$h9)kD;}{u!FObcwIUOjsis+wd(~4!3IA6#|BdKmPsg_l=KagdvLkI?jbhZNmuXSd{x%w5OccB!#SGR<Axsiq`7HzN9p7vaWG=fadXG#t@7$QmY{Ux2g8k%!LG0mZX)74nkgb#?v0XJ!jMLXV**d)X;z*K?;f&pC$w@~b;QPeT@J#{9}fNMgJy0-a`?2wVw-<`2&W}kk6U``K7LT0jcOk<0494F&W5mpG`VznVsEqAd??&J%{jceIDKoX4b;oV6EvQSD3zJ?cjN8N>CGE<etr4V?Fw&t(=Eb%+)T}b6nsBQ9z^(MJC4RS<>q#atPG3{Z0zUj_vgQy-QGBmt3;UGO&Z(#Fk`X{<9d48=Mxnx63`ozB+oC)Gy*=Xcjq@Tegp0U?mr8_WwSH`Bcyio)@Zr?Vy7qw-o3gB;G45L7hBM;)>AGkZae#$s`};u9c!2|RX|9I<Stxeb8QYI56rUF2D^yw<K!`R@8x3uB(SMU-70~OcqZz2rX-Yj*aPJfBWD;UyZN@^hXFrog;~VwirAYcnAHD(Xbm~_@2>HGh<bPj0sQCm>MbjoTakblK!^j#A@~<0>-~$uXG~Q0=%Bq3Ih{~t!Vj9K;dJ<opz#JClMwY~W-h!z(Ow^#_)nef>6%!%+ICVySsuBMSj8H3mjJz;F1|oa*0n?z#yu8AA}&Pe;D&Yxv^ZeoP7TOjrMWYv<v|!~JtzaQu~ddies$(I^YN#oxFhq1Z7{^<(zdC~C%gkCDu>rc2k=y;w>_+0gV=UmgUVhEV>Ej?%B_~cd+f_}UzH<wFm3#%avBE%D%L~5xUw(sIV3FKuq#)h8g$#KrD4sNj+zOxe%GpGS5NGW{;&mt;4xxH<pFYQH?=NU=~`pECHOr)ScQvRjXGg5bM=q^TP_~u)JqOyu%@R%Inzu8aW^<Em`;E*Ug==OKALZzI%gheLm>?U0Uzg|5L;WW`c$G6?2=q}K6q{FcH@!h=N+9kt{v@qbh?oQ&9#Fe46y5`hTXMo4kT%>J=UoNxZjaZ3j-hGmhY<<pN(bnSr$KiclPG}HM_dJxjMZ)dsCeuwL_k{)=T%xU5HBNe2ZdUdGmXpWbfnM?;V4lxu&kopi3NG7TMd=SQ<^lMq4F=LV7?@$OM^~zDe1#+YRe!W1+u#Q+l$exzL3!Nx{}?-cPA+t6(I>r|XN;^Q((NMEel6Lw3{Hb%O(o0{Vr7sYM6+X;WH<Bz)MsgI8Y8qsw@vaoXCm@s?8hWh7k66r**S9S`HJr3;HK{c8o{QMbKx;{B|;Q`i3GLreH*rIhN_APiIvc57{GS|G2jC0A>DMG%{d*rjWD=q^)UR<r#bfEgp+3}@+%-?Q~U{`j`_(~my$=8)DH-Q%shvMjj61D)0#`>Jx-Qvlt?!=w>}^p9M2$G1sL+pw)Vu0}r|VSR**+mk*CV1u*cRI|?RvuYv8_Q>9j397YmxhXlR!YAK#WxcOx2-U;Q>d)SMx58Z6LWzB?I}IjwLfu_p7Q*w)D9sm?j_}I$9+{|IyK6Qo=kxAg1C+0q_8?lI%Q*n;UdnWkKjl=bG&WsveCJ&EMUz^CxUR(3ouu9+yKD9O;-_D3F3$P-SsK)ia;sz1UnsOcamBE^Y`|d%OfZT+iX&s-pD%KB31)6+n(7XkE7wKCc3r%V$z3;sK<&C*J56<y5JxQ_WtylUUz{A<z5fEgietz'}}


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


# Honest CI label for a regrown index: it must match reality in the
# source repo (verify.py checks .github/workflows/mind-verify.yml).
CI_BEHAVIOR = {
    "manual-template-not-installed": "manual verifier with workflow template; NOT self-actuating until installed at .github/workflows/mind-verify.yml; report only, never auto-repair",
    "installed": "CI workflow installed at .github/workflows/mind-verify.yml; runs on PR/push for mind/** and weekly; report only, never auto-repair",
}


def serialize_index(snap, seed_sha, seed_py_sha, ledger_entries, ledger_head,
                    ci_status="manual-template-not-installed"):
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
              f"  ci_status: {ci_status}",
              f"  behavior: {_q(CI_BEHAVIOR[ci_status])}",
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
    ci_installed = os.path.isfile(os.path.join(
        source_root, ".github", "workflows", "mind-verify.yml"))
    index_text = serialize_index(seed["index_snapshot"],
                                 hashlib.sha256(seed_yaml_bytes).hexdigest(),
                                 hashlib.sha256(seed_py_bytes).hexdigest(),
                                 len(ledger), ledger[-1]["entry_hash"],
                                 "installed" if ci_installed
                                 else "manual-template-not-installed")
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
