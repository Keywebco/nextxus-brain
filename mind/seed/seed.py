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
TEMPLATES = {'README.md': {'sha256': 'ec41a43e57c39d3513ab8a51a1d7584e79c5a8be621771f4f8b3b03bcf2883ca', 'data_b85': 'c-nnh+j1L6l6|kQs2D#iC;|;#ERTcqdO|}{W6qG2g0j4^PeP%)0F>G2YFBj=f+r?opY{Vb_6z4r_GD&Nqd{ut!4?5lXXW+e$!vb3f8JPqQCrjK8`o6&pa1p0y0KrnFMXUXgK^D#i?5Zsd9Gt=Rx4juQ~mP!%kO3{Ud~>8SLnCFtUA5&LErhc4f<3^Tl%J&*}c_k)7e7b`c7|cSlddMrtyvHo6gngd^G#0_cj(vee;d}kIi0p8yB_x;$jz-BK3T5YuA`s|L2>VYh9VnEKRh!b`Ox~8V#A<2BJ(^dWhDOd%NHG+Rn;gP3OZ@UGnw#l?~<u=PSK26$Er$ZJ}?ynwhfeP3M}mez3u<oDGrB*#}?uo%4+edmTI5#&czK>D#^DnW&eR9tn19Dod(B4}G=W_D~U$f9kiUx$u?!Qozr!ihQZ@@3MDwr<OK4JVwv3TV2DS|7Q0)yDa_uC=OHd@y>*5=9_wd#!qd1?3Ae<OjD9?`w+;+cea9=r1MnoHm1`%%NJI975rA*+j@tSz9~5Vt%)7fQn15rmo|u7ar$=)?}l;%PoHbo>B`%v;cYx$!!4pa8HMO^ILEnhMy`a@e2W`9S0Wc+<j&SLq{Aoli7e2A1#r0XVQm`sJ3bvpn-a4PehJ6!`P!P4_Knr}85Ws<*jMDFLjReqb)Bl+y(PW3J)P}4N*R2X0KiLyzLH-`_FbDDQtm~epFQKtA$BnE*)#po2hNa{3$dFb>h{6Zee(2!366gx|G+e*wT^v@WI}0hzC=su1}jCXU#(o}kk$N4G7sNE5QR7WNJ@~LzOBf4IerM~itB-%EcB-apIqEn%2p&0T!~DjvPuaCgGow2U4|-7QQrtm&Q^)uOS1U`B?S^cpMZFW!i42-(!-KB(BF#*&B%;grF7NbgKhm3dDU&E5VPGn_$zMA%h%uiqtF)~*C72U8WBQDD`}XkgR_H^0iw2mCOCb{X_qU#>f4$V3PtERCeWxt-6D{$$dtFk0cedl!-k8EE$^WX{iDsAONv4Tq5DJhrn<850aUScJB)_q-5j3ms6bZ|Pw|hf9H;aUX88hchsk7F@(Aa`pmNle1C&CoilK2s>Q}b5^r-z(+7@<>EHpJxtlFn|u}h#k$Novy<)DtzLw!sB_}H1QkD7s%1iOx0!f34LhZxQe88oMAYkf5Jpe5aHIYV^c)Mg2tVZvp8LY%TS@wXoMQ^8PVI$u$!*QCTRjI3qy^9I=yJLGzn1cfLIGX9dXH*an~y}3qkE3;=W?p(KlcXmG9uWG;3o!z!Ic?pIuD1YXqn=iPma}<u@orG|O?NDJ-O9vU0dZ?V5tF)t|i(-u%`{g{}7`Y$LSjl~{-_{E~8Gff*%A6P}9>M<BJ0R%^iJ?wX*{z54z?F;xAMWODA2;)ejI8?FQXx}Yq|!$;mmV?Sn!PS-<F+iM?|kF89&vmad6HVNqZVvj9d+&d3f5W2b+R)^fbYonmrwc_5ECG3t2N<0IscO3y4;v%jjU^1+f+lP%enIb)FOIJoDV-%pO^e3qF`Byz(t|oY#}A%i6nVJLhfuA9Kk1JtlQd|L2tA9WMg;84eoS>`XeW>h1Y^z2fyn!r0vyefG?6kh1$2BG!eo3rNsk?Y)LhmN+((=63G?%G+!jKks1XfY%YfxBXgTjvCz-~LJ{afeNQ^wdg404c7&K77snlR2l)`pM699Mnp-<gp-4Ii#aYs@4ekM%Amt44RDB6m=(fSObKOGSQ^ZxGt;HwOt@dbXO3n0w5wqAEN=ND>5t$DD0Z}0tQ0Vsn>rZ#r_#H54Zio&=P0&)11j@p#nWwnPr;)$}{~&fq;IiXKQa_o?3F-yhG+QEdsns3zxI*U!lZ=22$*Uwna*m^Z%)8{2p8WOW``hai(N{vp#!`WkW=OwLl5ni~Y%11vFXsn<nZ&ND-IBGTcHW}D^X=z|Nz+4ZA*vTw2V9Wb;lVD>>HnX(e`e7)FEnvK4%BJN_Zh-H6Qziu0^W)2Xcoc3n2UV=HTvdrw{y)PjI7o4jYh19(V@c-&*lIMbOBwdEm9QO`H~pF3<f4M7(dUyf|~U3!8E1DuKItyGaa?Rc!DH@Ql*VTNz2*;5LC(+$s;|<U^wra`^N7YE)o>wzP0$rHvN{Mx2*e$AUX%A2sZXLGc6cF6eyld<rYCwjyEUWI+*R&z+yCW=~XC=M1BY!g8db3+zwC_U5)%lo&m0BtsxMD=tI-JdK;(0LlnA5OL0WE0;57FME@pEfEY*VM^Qe_?+J@g%_T?=n&*RUIMNeTFcek7gD8YJgY;l%!khwrlJw)g*oQg`p@6}bSqG|#i6w3rI~0vP8huH)3=CzT$SsL&2?FvE#c;!%xAsf<o<t!j6g?)9!h=H3&h=t8OW~T~js<kNAJUDv6OyW;WZc7JQkjYb&IJFd!q>rd`{ch|y!<Rf(Ns`)h3H@c+v^F<991=BO`P+C^MnmKS)+JG+7a=1s=O0HQ|aS0$zCb$mzfBO3jCmDw4)nQCD#s4LWq(2)H85_<Ee_`Ne+GFU&CX|j6z5J4yX%O!`>wxd+hmCljuIgB+E`<utu)x$>P)PFPC>$@2)Q2&OTh-E)<$xVz-=@CM70KWbp*;6GGt;u(^(rZ3o8^<<3q$O$MGSc4>zZjQhTmDNPjMQIs278ZgN*m?@ibb1t51@Gy<L3InGNL>=juo&dy!;E#ic%uZ&Bj7;z~O?i|Rh5Go@n;CLRiU5hX@1$heU*%r7Jm0)y>(;r0LoNcETdtz9u17#%H8Ax7^Z>dTaEz>G^gW=5pO)blp}n{|I{+N67-->`xMe6z3~ptSAhQbCywT66>QM<yGgl+pCgPqwTfq4{Ywv3qtZ(1{e85o#LiHEd{nRh@o3;hPE$^fLDodPv`~1~-W`?XQk;7iWbWbyF?b?<;ANBdgu&5|X_c=1bUl3ng44N!>Fjkr5G4DI9YUU=7!2)9kwF><XWU>!3SSReCsz*6W_<uH9m!xA^D1TvGn5IQf0LM*Ro~L9~sY`>}&NRaWu*0Yq0}D7yt)2`(w^-7qAu&}#T{YoVkDVLhn+IMBKGPwJb7{XP+({yVEI5pZ2<j;Vhy{!3jwcyTO-4#|AYTJ(I?s8>e5$5x292BpdV(4bOgMuWkKofh+?<a{E*{F{S14oDf8ae$<tpCQ02bkCLg(gBf8d!Yl{=zwKw3&POHLE52A@Uy+X5-v2K(@tPA>!^7ko^<(ViCoT^i5O@@i%q=OfHaW^j)<ls~{)ZsSGUsooItAeko#hpm7+L%Qra5-b$zEzuzcI{~uvBM<2Ob8f%nT;V!v`f+gl64ATQ8qsQUq!-r-Pe8}BkqkA-e?l<RIz<GDu_HmLaYSTN%CO>52r@PQH*_S-bYZUm$mC2SHavAgYe{sTT1d4to)Ak&Gs%`=K6p$gC^S&7!$iWwRf>E<KYxY|j216X#*TgW>H0c{32`Aq6)KU&jS>4eT4E-W#bk%~1btm+%Tk;e3ly0%#CAHwR=gD()5Z-ToOg1W)5}&hZfs1HvGJ-*n;zLD@su>4m_{Q~p&vV7#6gt^JSO^sFH%V$g46;Bwt%4AUA}pHb2&{kbgBk+n?UM_bPq;??q?}td7clAx_E!{;rjCDOOF4UKEQGA#Ko@+FX_So9H-3Vr&%F&bOoC{9U@8Ha^`qiESb9>7|*c5ORB1`#jmaV$kUi)`!EruBATQz9W9i8IaN<8AZ;7bipJxB6qj2aYMl3NF)t;p8b}#T^3*2KgwoN(i3Zk9Ljs1S(`?b1TuQt>bHK#@M7vDOV2O-E8GmJ-rzSNnd$mgKYq<vpif-K$hf*A50Af<U3MeNY>>4%hv*)}Y6f30R@O48^ee!|;mCtv@K0IK?ug^vv<H3P~G+B&_{8YwSa`Q<Bn7%>tN9=`w(LxK~2ec#>v&Qh4F0i!oiJb0-3Iz(8K3WM&N)M`Lv7dYF$n+5{6n}P9X|hP+>!YGEg=KR}4HZq<N%Ij&;gxFa&MERFWw)Uq58Qqj11S4^c%(+<nG;IBN$X7{IvHK4TOM>vYF!6LdqAHWDS!54vCcZ87GV%Pr6%|}iBI0kcu(YIo~%tn1;ssSX~+a^R%tV%_}xQHE2)%`)NSr8)gXVEmwhK~b|A6zQUe(&bZFuOH=sMqFQ)pYN?V^aT|V%zE0k-wKLm#jMUGvqMoon-iG6IDm!HuajE|jfb?UMiLwHr8-(i^io#$c`hjs6Hj(~7B@(On;elu{_gZ8$Vt9|o|h0F(B(8QF9_6a|0sA~$BA#mXLJ@koReZ|Oq@zvJ^j$t1%8I2Y>r5;C=ciMLXY6w4J&AYqHk3Svi>x_4||LTT>i9f8s@WA|C_z_>qI57(zj`)G>`f-uAm3$Zk5k*DS57IOPeq(s;Ou)>Q3QK-{G@$Z35Z;?&sNhA(jIx3UxkY-*$&}pCy2vdlm1qrWXwV!^Qgs^=LKm~_bT2Q`^!uZQWhyDoav7Pq+{grZ4Mg#Z5+R`nU#Q(f^zSzK^T!(!*;!EqzAp4zw^}7xjedyf9but=dHNpW@D4&xs^ix&C%lxt0HFJn-l>kyc$G!<90B<>?EB$1!DRiuuEeovzfUF|zo{HZ_f+3Qb6y}{3;Lu=ANZGv%q|~8xXeQ`D<lFXWs<QSz>k6jzuKRr)*w(*Cqzj=g256uMWTE@tx(cHO(4Rrbx){Q5-pOA?Wm;hU0uh+%3I$gnbNHC{X9#nfjRr!=@LzfBg(~=9J4MNs?3T9oYZQVxLzdinh-?^x<yX$rjF(f!LL2+YW&I3Uk2z2y<9%g|NQU&p;c&RG>p_=TM3iP`0UGJ<j<%{1V(a!W_ZKn)0AG5b3sK!mck_aF_G~K_Ykt3a`fq_$}f-8E#K-#e;A+-BVPcM=ZTClp7=8fZqkb{(nK1GNP4Y*>rKGPTFPyfimAs)oJQQoo0OXuM{~YX7YD}0)ORK)=km{N^fwm55{Q>P`O|=u@)-OlAMW%wucz{d7TSLQa`k+*JfYnb;+B`86duLd=m;kB=*!d)!T9%AQ{f4V?^m`eU;VKviehn~{}gIUuDSXeiRv_GbY2HR#_Jbm`FtUG-;H1G@r(gLOt!9oHTs7G1!aqW1oZ+>=G9C>)e%VzX2*G@9(zKjH4zL|lYy9qSME!m>9@jwP01q+|2@aQ*s`56@|>nuM}r^J`b&th%B`v!E-&=0-HlY1%5Cr+nH!I`=;ta$AmyJKo66)W+mrU3WcBC_v7=lrxq=WD{6{kYtsjOG<@Km+C!V~5RfqQ-N3TMO3_W^t!5d0~x{Iqq{U4QI;Di'}, 'schema/record.schema.yaml': {'sha256': 'aaebc78a081cdf6f5acf8173bcad3914ce92ed534120beda0a0179ddfd6713e1', 'data_b85': 'c-oCu+iu)85PkPo5Su*J(mDy!09_XWjK(O?CMn>)v|Vf$TxoX2gd$~<T3fjQ{fK^HzochKUDmNTh+%*d#TjzWoH@gNB(A8it`xqgsFvctfBqGPCTT>iOquo5>peNItPxL79*Li<2~HM45N5l$?#x9e{_MMXCu=S0)(7EbP=4FZ1(qp{O()1~tt-fji`TD(-3k>Ja9C*TsTA+26P`jQ99_4{r5T@z&^3gCOj~1UWC-Mp=VelhQU?CmIJ+k!O+gtPYASc+){eGV<gIQ4&OR4^UcAAsZSblj5h@aeH6EcTgS~c6*0pp(dDy(8B2YO$xf}fg;io_sCt^G$KMRoyRf>bZN5TiW(UghSsOuJ^VYpz`BG!d?`$ztx$1ZUD5>L9_z3lzG2cCz1N^F94d!Y77xK_sz&O^%&2)t~Iz>ivOoJ2zKwex{$JkTDY0+il$P(csRy@zp|LK@`v6SA^Zg#xmZb=sz}Uh2Wvwn*b-+*oCh6%lO2)f$@oSf_T%jHa~j^U=RYawu|m#h^={@KnI)BWHerlR9N~W9AoP_BYU5UgUqRPV=SAKRn5Q$XBP2XP=`b;|E)&%R($C^s)qA)<>R=&}9R1Sr1$`M!rfeBW_=uCw)o2rtKn%*%<ufDH|c|efpN^*4>NJ*nqcLjS|HB8G@l(0IIuzK_G1)6EHSiA96}Z0`7pAV(F-{5x6SD`np!AE?>!K-@jOmiyM3I40J2&h9jQ+O5F`@3VUYgHr%#8-*CC~+luJ<L0m+?-Pe-1MBZe+U44B1<n!a%7<r=%*JH9j7mbz$RaTb>U22_sSyNtA(v4+$E|d{F1w<+;-lM*I+tZD<n}J{Dc;*!UHy!N7^Use*yVmJ@Mz&!lOMD2frL=M{osvAg=79W=m1L-u5B)?RZrL_k6;QDpx`G%-b01ff9Nd=cCno${P~C)1s4c!4n)SXESj#NzD@ZJ(X(r?j+450R2N@jc*Fe;$BtHhlXUhgxN#}A^ezCk<Zzj$zN7A->;PqJF56}_C)qseVG&_p=?YUUcO03JGl4l3fJusAw#vNH^@O>&1iwA2|A(|+zv6W$i1CFNc4oVdJ@=oAUY;Z$le4v1X^0;&MW;HmNj<jY4;a$1CMM(F=nkV};=urUz%s>JbNMURye5Tn52FHA)WFinpzA-xY=!a%nOVk*Dynotb(sJjlYAB3BhaX5=O`)=YN=qNsLp?=KwK@!GN{c3#Q<(u@Vi~NZX?ZNv1nZ%<Zwf7KIBn5L5AiPH0lcl1_tCO7Q3t48jS)-JAs5KV2I9b0Vk?#QeauBHw~;TbbnCMHI@%AHevrGn<&>t|hE2XDMtfuEJ_AnroW_jZxq1L*x<<{GL-`!3t^Rt(O^EjEO8P2G`H#<>LijmaWKZXFTnC3rgXJ}H>CyDP8j*|r`anZpU%vYJ@+xO3g}@)`dvDz@z$NJVW%Mu}?HF%)fwH)>Oea4VJ2K=^X83>cTznvBee^c1Ip!`Aly9N2X@dq@{PO#6Z+Rxw#*G4{!I;TcbRFpxZ#?i4`*XVVrYy~QwZbLsbeO0}meG130@`_hca}{95t^MuFPzz-3jMrL>n|@CEahl{TzjdWa%eUBBYFp7%E!+W@uN_IV?`Bj%POFO95h5v>H5m!bjf|j@YNfNjbsaDpXd|cdi{X7fm<Eo<N!g!cvJC4Home^7NDcZj+0on9!|<WuP!fMy}6v%<Ijt1`iYRCMwKqt??B&mxKSp~6-o>aqT?jPeC$;IV(V;;ih~^U&yfep`@C0m3|rj5xw)D=_R_Ox7Npxzn4SC&Tsdd{'}, 'verify.py': {'sha256': '520db16bd64e4f3b44f095a3f6c8553c9a15a3ab597b1234f513347b90525747', 'data_b85': 'c-p-^Yjfkck>C9*Fib8ccl5BG$yQFYo-NmmcW08FnLXQ^yFIO<qD0E(nj*C%<wq3XZ@+#3AOMn*Je9kxR7NI&?na|uXf(jzy%?^`VmM2(VVvEG)nj#&XMa5KJnwIDkt~w95R1GJ)lDqsX&h!^nPkyGTvkz<%tW50j{|WLukxbm;~yiD#dpvrj*_Yz92}heboKe;+0}>7pTy<W+0{>%!Uy<qS&1~9#c41SAJ0DhboPU|Q`qj4>PCd(J}+(;X?}lD#miM1R<Q^x!abZPL;SZ-Jst<D;oxzZ4#cO=SE7v5ML(QZ>#$0)Yq8F%Bt58ZpudKdlp@K>DooQjLcoJ-z`C9d6|mAm0g%P)@u19?G0@Hw>Xu>^7t5q9lROh)7Ktcc<^Z|?G!gJe{CF{3t;?HXIlqacbs7Ux-rmIX+fw*p_9zx%lCFzb#1FtQajb@4uHrfHV=kg3yw376DTC2LU(6YFk^$_W&p!Sju8VNF42zMd!dck^0_Hb)fj`nDEMxdlh1c-^voxRI9tcs+!!*SANV-^tEBG0$S7|awuH43t*fxxSIZ>Qdz&{)mP<L_um-Dw*=kIy|gD1F5QfQGr!km=-6~K(6*FfN6ou;CQ=Xntc9Pu(7f!yTq7NNt`R6Th8+d3)u2~zmDLPFzgy(|H|e~Xh0b5pI$VSJaTYouZ@zX`MJc&Nl=u#7=aqx$b6F4t)lAc09FR$*1eMJ8T~1=1NVV;F2Tzd__-Du4@d7KMd~VAv(ny(;oMXqV075j0ulLx6B2%A0T%_rxm6km2)uxlAhY>ZpGcKhRufc?JIhN)V)e30V3-W+6bv=J8FQMsd*->mp^`amkPw3?b+thLb;i4G>fllq-<hepSRV2wfG^tm2G-RDhI<ISNm{u1F;<$`HyLGz&zjthf`16ioe$pWlS#ji_?!$WsJeH35FVFDIstXqMqEP!kFgZO|f(8lFj+eJ$R85NnV!z(aBiP!=%^qaVeq>SiR4f`RzFSfn7XB29q85j8{N5gaIa415FgvIIhAYaBoZ3Wnr^Y$<-v!wmU6i$S%jcn)gyT97uciX?*p{`Bc@=NBKo`*8lQ|Ko>GwS<OJMnM=#n&VoSK<lsLVp_xtU__axcQ6KE3|Kd4UpxY_C7F(zQ?F5Z)}ZPj$#FT<KcngFQNchQs5lQu`6>ls!O+13<RD2A@O6&3QPLm4IDzJ%Eh+ga8WD*J2cVuRp+J=YS&8Fl@E9)BA^loC(u~4uYR0I0g2x6xXtq{4@JRUc9IPN{!%YmzjlBW|yN8oFPs3zsNGVv4>Jf*-zyNd=Ul;If1VsEMjt7IRhidl2`MdAWFZ$oW!#AKNMSM3UAp<Q)G8_o8lb_`{Coq?J2F4~8f4ThpsmJ<<lMW&?2fQe1J!L;&de9(9?heGe7<dY785Z$95EH|{D8t1NBnYT{6f=MTc9pOX>){Uo$PX-j^Bj648QEqDMdS-P%$LN$m&ja@hHEe|ICLZrC6k3OoTV|kjwFgnI%Wl$T+n}*%-5pdX9L_vt0TTKNWf`(qb8-KuG|!GNhSmP775su>kwTN3F8AAF|=125Gv|l<H!4WHqVEkD%Hcf?1#ntCP5h{r^RrGU^Z4OuyW*<4G3j`{5Xe+Nl?KTfP%eyEiP#BHFY6d8pLI^LE#`qEr1iLlng1JB3{noC?Xc)M3zHh>`;!Ar4?WT87YuWR106eCFPL3cntuq3vyJCax{Td0}y_N1;8l3UXpD083Vz-I6r&$@qEaxNPCN6bq^8(g0DJ~(&Z8zsH?O&+R32@6E|QLauBl|RTY1N`a%c+tji;G>pzv@HMkEMLUFJnBM2aOjP@1dqzV1Z0sJ@kfPTK200HzLyd!>mLvsmc;|;g3O*8#%$r%aP1Y@>?WQiz5SXSuB%lPY8tYlTP1V@J4fv~M7el2s*;Jid#1CFj|;Q!`etl&4g<bOb;g98rO&M(EO*m$J5UQc-W0>Y9cO!0So2eS`86MqAQRbImLr-Q$K`1Fo@NwWvCiA@R!f9MB$ciAgi&nx;3NQ<y|qy~@R0+tpE20OikI0U0f2l`0V6f&Ao6W^%Dtk|vpt0@_^Q#CROZ1$D}k6K9|S;Khy{_NBDimPC;Dq<f54_QRCD%V0ofr%^RFBDDaE}h-Q^yB%}`_Gck?8T{j%u}-rvo-&kCuXmU^UI%pxZ+;u7_mhJGFnk5cJ}ylosqJ~5p@3W4!S{)A|9Y;1DW#+@9&@ft3N*L|M%o&e;oGzan%3!iTt-e`ReyxaB%tltgYJ^T7><@Wb^f_Cv5ii^T&@LuC}&(bwn*M&VT&e+775-%+o=C@^a|>ja}cJU7fde{UzGGdg{afpUD5m#^0ZRI=}pYEb@*#@s;@c6`+3m`QqL5ujfBA=MtJKbj$c}l~ieL%XPWNu$*N%Ul*t%uF!aQVUbXXJq24M1yzR_)?XN9v;fcn4K`M`jR=CEpC)mIx=%Fb_Zhr<QX{!I|Bs(OT%5n#b2M@YT_~RpuFgOH_yaQe$Fr;V$fL2xrgyMpsb&Mr4q?E5k+aZn&`7pu77TN?PSR+KCTogzo7$mRcP<0l!2pY^a)|#wr8O*onH(G(K<ooS+Rs4Bc~RtrfBrCs=oLl?3oh)3N&?Lyh!v;2eDd!g%7U0S%Vm>081LNx7G}xH59mp<z=t3}-bj-I%QkQ#HKK(_f$@exJ&nMjt*S@4MDuDm<D&^i|K1<IdhyRUo2TbMq$MJR+Z3*tYe&6o+}w>vCr6VP#gl;%h7uN4iLttW=p6<%Mu_G{7H=_@KP7iENb@i%{kuTFkBO5)Gt}<6lXzT*M)?{7uKsW993wVn4bl9{q*>C99y=*%T@RMl2hzZuRYmXxc(-8!o4kglWlrmrCd0f#&%l^qaG3#D#5dvuBL^h%ZUDBvt@Zx&ft7ao(j@V2d_3wOPhf3KD^fsqh?;X)Pc^zG6s|iY%_M7NlC_hhb!N{Hh*|}LhD)f!kvQb#CoJH&l_6<}+xN0{N_OCXETlY!PY_r;&8uQfwrCNiW!%z*HIG`Uo?!JcGeLnN*!}*uzeFzq#9gy9#I{O?6*#5+NrnTS;^MGj0;KqvESx-(g%#$Jcxl3zXc?-Q1?&6*&5WE<$JmhQW0S^s#uI79Kt6k7zAj+lmi>kXdIBs29(;#fq&Ar6qjjVU3J}0^U@8~`TUZ$sWB;w$-s^cfPXZ0>zC_Z1!+IYG3tl66=yko?gaB=JFKqJi6yP7U!Z0UptnBqlPZo`Fg+rvC6FIe%znYc_uG**QmHY~pJ97FUto{+-^D4<rz(MR>#ucVPA~AcUHcMKq<0`?PbXX!FyziCmJ?WP#P|H3i+n_(^<0w~0b6?`xRHp0@9=(_1paleauv!ggxNg%KK3wYc1gaK*%yZ1$q5$Me2sAM@i(t;ddBSQ1^%Oaci`^prm2xbw<XK0s^6_E0C6+m6F2NelQSP$qV4yfd{~|3ViIkS31XdQ|Ju({edNF20iKl~d1*=8s;KN$(*fy2kFBO?1=(?X#Or9w7xy{EJW|5R;1+PvKgQY`;9_dyv4E5VG@V|3SHk!L6TgNpdno&T5wjWRhqOX1qQby|uFR)O{KK~|8_8+?Jv*CZAWU>OYcI&iCK$ua0P7DqZ<CVVn+^wfa2|^=jf|VT3=h1{kmUJYJZ~dmdB#2{Z4~-`{4*m)54hKwc0~Ri_<TW@_Ig)irhXH$$6eY5cahhD>H!x0whBHJD7$JjkxaW8g6AboxaoXOkgX!GwWI_fzeps=psA*78pD@QK->JFrn!^|$Psm92y?P*I+G|nki$-|B17h}(E0WwhXl(%|LpN}EZ+5P6a6mWK`3P};gE@vP@TN^e+?XL{{nv##NARb`YZV8f#kQHi4;n0Rc!2*=uCJkmB+hK>fjEW+9#i{E@_;aZwj*MR1+Q}47zo33LwSQ)N|~DSEMAI}z-CRHax9|a5Oe7|c{%cbDgXKV!0RcrEyGT#c!_Jar^Xwc>M7-0eQeaL`B9Uj{a~Ya_E5FYrZS8Vm9j20tK`)mNQF*M4Gh}d<IA1Gto0qH{<g>Qoh!G*#sLng^gFss8gD6dfrj0!_6o(U4KcB~wZs3m85!SBFgDvJAK1(l1~;~Gx~TBQ5$vFKDWa9zkONu)Ibz_%t@z)P(;`|ZeM>5Xk^k-Jm-3}Q_$mm#{k<WbuH#%jb0Nd7>JXSb5_e&`jt_}8Sd>Z(<I&gd;tLx0DEkUDF9+8}zFzsqpw{a5iA5F8UqbwOCTXq+#E*^DCJ|v6IVP%UCptB2PpxVdkugw&BG=+Yn+9hKmN%V9x>$rAyZj#meS%jJELNIa+bZ>HNS3RX2D7XzLo#;lh|%3zrD4ye&1(m`dG<nF@1gG*el~}0(k+$UCfRY>hBtRTw&4-}k34pVZ{Ei>cX`-`ts)e*$6|-wZS$n@p-8h4ol357ae$*Q9JwA%;D34@EeU;bYDBO5E#h?y%-Vrckm9;ZMG#6vY_Vu&t(erFh?04=1+`b@E1>Z%PIYo6L|OE#6)*$S`HOOj>0tlP&RH19?>J$m;xm~wm!6>|SyJZ?ti+(&a2nu`!J^2QNtxp|e^{CMK?wu}^}xs%{taCLjj{tD4@d6d*E`HU{ggz`^5_w@;uc(s6<$yy6;5!}0JH7YU_2HX+D%fa&1k(`l|I4*2IWOH#mbdaBpkORL8!tiFUnKj>tSAM<ONvHQm%`58kX}UIVHNSnUOnj1Kzmt3ELpfa3|6C*43i_XNY<SH}ON1T!Tdbg_Wbu!-z5zQ{4LVxrjv8W5DuW7F9K;gvyF?2rFb4LIv`9s*s7W6pJlO4Kq2i7=VUHz6?a<w0#Hke9Eiua<Kl+>?!(GV6*TxL@4NqDlegp%nj0}9EJp|MIH%^_ku}z8I{L?Xd-q%e!hGrz;%Y>#jSr6nz^(zCP(gh`<w+*Q01J!%d$4sMU<dL&dUJ~eDG_YWU`wlq1a|ZHB3tA=wt7on|=jiSTmXTOY`EfnJPxYbn=Gkr9f9u)Z@qpwCGJWPCI8q!9H{_GM~J$<9LQ9e-(in>`w7u)~C56VMsDvKH!89jdTmN!(5B48WvZP?jDgDnCjxv;6`|J<r8=0dy0f|O7VPf9alc?r)}GqfY!F1rTtYEe<#ti88-`~p_*f$WCJjofmbt0wcv>c^M~}m6ms64i(OaPMS09ormRO|N?fKUk(}Cc7os`{|M0E>3IUAa8OBaNqNlPU$NSAoQ#09Pv@0f+`?aegck}eG0lI`#nG{(^qf;ggRn>NSo31kCp@~4NZBtn#(t|HC>@qn^fs2)$UD(-JC$v%tlxDQooHtp?Q>Q6sX_(#8-!1FthFrGpGb&y`+PjSi(^+4zji)wPWA-japW0^dpD}<WgY_v0E&?=Nz|L_rm7fOD2=AUj3v)qbdLa;=p`+WEASpTuK8H-K0jhdW7V=^22F#Yl5WRX`MiLY~fT-C5BthF^RE5_7L=S_B-$3^#;csFxmxoDo7=XPBJWEIyyxCXAzoF`Ji9#fcWw;oa%VNTkixEQfZ0$S$%9&EVksKuzGt@y}Q}WfO+I}Llfq@#~%x2-3Jsv8JCZJ_i^svkPNsw4@sW=6{iB$*zmKzBbi8436tvN5xkLuz{Dw<Tqk^nMjB^8|*;#qjI$`kR7j$TDi-ky{vk?Rt0EWS<~xNzI)kaHcV>5%19d(wcL<qSbHk^dw<Hr=#dBuVTfaY675Y@{~|7yjX5qVz+pVwjDI$BYPfG4z`~aT1Vg<nt_?-`<BH=%`v_#yxogkQ)ut;&C${VJg1GfGyFCY^MX(9_>o%*d|O<znM@rf*~0Sp~@GeZZ^CgIM%)SFFP4aVx$E(!DLBsqC;w1$ZE4dGOz#K6R%VG47!!y#@TapvbCVuQHUnfO#{|e>yorClWB+`az^jTGi;nu(+%d16`LK2EUB*Ij7Ja!j$5kv)F5DsRPIR$8r~u2lzErh=AMUj!&6x(NrI;LD!5Wn2H?=w2inZm`wO7a3rt?hM;lx^sF-fbryCqfbTOnujMe2C<e2>$1W8?%etTzhstVM6Dq2O)!;>yqAK1%c6{B+eeVtU8b(=}v_*nDYlLtI{!ibJN&%0m%K9?V2sDv4iU?lQewaV$sGc@W?1PxP<)zJf0lwgIBxXiAroCn1^^T!^v#weiw7XF_J@?f<=HP!Sy_7sV@IQsjBe?NJX-Zs6ShpP%RKl!>^tt*)%!fY5kIQ`?1m5K0WD#9$m9$azT^M@54l4>U1JRYdmvudO81Qfo;XczVS$mn;n=jcH@`6w5?KqOdzzGJ-m4cMUH_v~5pi2M_i{!^fziw4wS17o!NPG)(N-+Q>oS2H(~38wA=?KPGi+?KOs%BDG2>V1Ce_1rXI0n4liP_<?Ls2p2nmpFw0zd=B&2Q#Aq{vXTk)Up;k;!A&7UI$xqUAVl4r46)GvC2BT&GLK9ftE3DrOdI4#VCYUypZi|=m1jn$6Tq{$Xt?q7(n>XMZma{;RAxofau^~c5y3~`<kAhfm6lb`iNm2h;u@R{U((<>xhz$D>Oi1EQjsHMs+*HKRN#PaoM8>MF0XFTbY<-4YkIl&Q!Fb<HiO;eqaWW#>%L!)2?gHxysv4&@E)XMLQYa+HRPS7ZVwSVFP}kmisM^28CtuWQ16lwv(mHrrSkVr|QpL3Uri>*mSE&b3Wy(y0D3kZ~hGb^*?^>zk5f~?}#`yK9r3Q?P_K&hTp{lZZ%QCD>U0`^XSB<38ON?*h(T(KpS#O&s&02=AVjC?=mx|*gPySo^<UY-DPqdE?x(SLxM_aSpgWW_Oa*$tAw-Bj_d|ko=|dw%IAP`DtrK?-FR6p&mzbpZoGak)q#R1@k=Yu<wC;fZ*}_Sv_{h&#ey8U1E&$mL$P<UAjrcStngn-8X@f1VB=b(?#x-S&TDL$kd{S}@%q6Ko(E!dW9Di^`z&snQ^;T&)AxX`7EFH!<4m-&rW<*O2kgC;LW2io<-jS8aRpa)Ei7P44A4cqhzmR&Ra)nN<*+sniuL8JmG^WyMzbCoxy26fXd7WJLGn!RR+`EgO9azZ%q_zBv`m*UK<h^SPjZ_&x*NK$C49MQghK=@@Qk$z&k#~(3ql*pjd4&#@sBzbwk}fdsRNtorkhS?C-mlKkUdml$s({fJm5JvnO5JzR1L_*bg$`<EM7O%s|X+nV-<;#DM!5O0S&=?Aje`pQiD2ZF1Z<{_LE4IJdmb#ZlFQagURvW%X$Gu9&43be#$^4uLe-4=x?j;V(1Yoy}`iak~w^jh1K+`lL*@6P}0R`PvbPi1C;t){^4M7IO2`iF6w|s4j=6G^G(<x*aLTAEc~xui8Q~Di+PCWYvYHY6{DVEE5RYf&0R8c<6xU`x$9x!zdCa0pdvJE)snlz(hyWZi77xEdb|fd32{6+KAAiX1_QKHl)%4BatQmZTO(RhN1hP@S@%Ae0T(Dbh0X<sI=dW=-&7=1d^lB03H+O?T9u>WkS|KXAq`1}pN6#fR!gj*Tw<BCgxXG&QDF_k+{P}vF~dn5yBB8|S>z4>vZHTMHkcH$_BZ)5o{}+`@SPZ)de$c6HJxSK79sl+SZ-qINNEgLJe`fe(%A_#M^9(T>2y6xfLh8(Gu<qZXit{a`++47&nsqf6Y!?#i+PO+qjDCaiyKwqVXZ`+=t1^|Nri5mj{g1G<$Lk&;=^}Wl72cMbGm^(tO|ne>Pb&G438gnranz$K-1P?0O(yqRo}RpYG;{%6K<-?nqn(s<+4LA->?SM$#8V?#=cpmVIZ^?@Rcs0u+>e%*T}TRUo8Ys_Tfv>gHQl=zCk9en$p*XIKSm1U;D|1B!Dp38Rf7^k4)cmrPXouZ_5>e?UbrE;$^a_N$#@5ZOl4PV&6H_$v_!4g8FuD1&~#jN9~0V+&1s{f!HrM@6T!3<@HrAhpIR^yrta76h|`QESk;=se})vgE)4L?{YJCt<QINg|E<}BYf3;n-MHyu_IV`#t|&AXtiTkx8C}#ukL9^v^4=OL2c_uRFVb=2<XTh#Z}wd;8D83S*b!7yIoHl;ep@dMj%#SL4@rzpXh#_xDanJkN}S+fgNHaGy8)ZRtnM1ebEL=xetn&CQe^zJk2dpYYAXaMl%HSTNtK8e%jx>%XcP~YC88#FWLLGiZ6{F+Xj5v;533MnM2ata5ru7nyAy7@rDG}H9%OGLfR+a&K{>p<V~mtw5+F3Rd3i;WepmQ8>%48T42tx=?r9Ll3Mf2>MB*XK!vW&z0?L$yEFrk8K@}3Abk$PP%GX$I*eQ=r_@Cdoe2<(Xj+YizW1+TGZ=?$GvFE948H!23_@5|Qwc?7ht?@AQSr{AX|#@;mO^7~Hx%%i2PV;IC37!dX)x2dpUzM=1@n;KIBKmiO6r>!<;5-C7-f-r3r2p!nQO-pEj%CA2(a{tbT-??SSPkg!~p78QAq(kUn8@VE|4LlXsoEgENzcQiT%~yJ)fdiv)QidnpgJJx9Gg4!D`u}`<hi&LuZa^d7@+*UNPt9vxzyn*`!n22da%ri>J1GmLV)J!s7bw6fK1WgnwhDE1qpBAIky$jmI02I(ny$aFEx>C(459kO0ruTh~d^V6Z8-#Cxeu`AV)+c?lTR)0!u968PijpgwAn$kV=rupTm|V~E0JVtR~_-HN&ni}xB$g4`ko``ic#VaR7j>Fz9!H=&g{Zl}W-ms*X5Gg=+_OdfWffW;w9C+(P!BYR<ztow3I#?@YXA+#synRuHOKzIR0y?F=S*LYz7=t$^B&vGa8MCk{Oyy4m$esDQ9Z_qAz8xH*zP7evKY8NF1R`vSsc&0Sa=`^TU`*~h9(K-{Zz#&Q*;WYM4<)s*7dFY+5a@<~5E=z=|sjPZ8cVn#=7$!<@hTW#%2T((}340snN8L{6E~H9QA8uQxH2_WHM!*>!LaQy8)0cN%(ae<;>7x}t-nKi;te{(y?7rMnY-|LFb|c4(S_adhjPFBh+H$KL#h^yEZ?mGtaf@x|GWY@u4uMX$)rlJoIl9B(#Hf`ViI}41xQ@)8bSP~+wD)CXIefe|P%}#BWmM2CpWj+NY*yM*ncUXB4WrT?LRz{ZjJ8b3N0;>)jAPu9#T1Oc&?b+#2*V`N5ZO^J*%YwV3)Ye8t7`sHy@Nlk>->%S03=Es=rWl0%z6pAlOr!_we?axwRE#(w?p6Xsy9GsvqL`KDbX6aF8qIO5~T2ATe`z!Q}ahQ>+!ia<c;jtJUE|32#gN1@n{04fYZsh@u@c+QGJicmM!3@Z0tU7vnuMY+l~CuS;o2RJd2@DKtrqc(A7r7zI~L3nvPf>DED@s*Yn|TBqTb70+Fny-z|DH+fgwMHTxGRH}g-e+bA!U<w}bwd<Yr}RBMl^Hlu@fN?MuKSv+J!@T#x7bz)xODc8nUNlu`S94m(HiMq8==Luvd&C#*f3bCUm7XWsWD4_;VJ*|WCpt~gr%J+a(Y;o~w$!<D%yp#D<TG4U;cw!gE)<wLI`tftadCHPY_UCkdnYsnLJ-dW&TmdX$oo*}?hw^djQqp4M3pF4l<hr^M8-t)HQI|ef#X6f)X~wt44vsxA<d9LFjeqVmrp+N~D555gc;7t^Pu)uF7B<s)_!=~A-2`gpe<#k>#myX>TUT+bgWx)oKjb^4A%HM%g_e-)yP?S-mQ|9bG6^KF5+8`StruHcK+Nl{n>Sb^8%y9v5%b+%a#hikV1D7cLZkVp?HEs^jzDu{>ST766xUC1lC~YtX~n%u<hhesXJGF*89>c?0$ii%*k!wMvJr6sfOKfJ49MHBjUAmDHy?woYgvqyHH%eaZDMq^mLUx>w5E?BV$`cw{GGOno9dHZ;Zzzg>h4&fp83>J;VrR)0lFm@Z@lF!JRa#&&+K%2`^-x=$WxZ8<1EB_3=ODd!@oxIrroY?Mb~CkHN+<bi3J!^(RaEh+l=a4+ST3UWLM)znN|A;2HytbvK*(zF3+**Ik>@&!8)w1O>NsD2w6ly?yhESUo<@5i&H6KJCL7!di(zKh4}d4^5fan+xMfctMzwSd&yx&DYp>ORp9i<D9f0){eZO(^ROP~;Y4EEby%q5(*>>sd}~g4IJFXa9a#otb@*Cj)7VJ^>!bDQ)pl=R$tQSZ_%;UcLwur-F>W+eTk*mvIVziUeAG_5K8I~ZK3oGsknH*{XJmA2$H<S!R>7Ca9e)@>7CWhU)_S;Ou0wG0c%a^jpmece+!|OmSVQf$9BZcz@?V*uGWtF4-F5Y7EHmiF3{_7gZ{PBL14pl>%cvpTe!xWd8dJ|AkFUj#vzYE*nYK)u{>;s(Gsi&N)+-uhzb$rAHQ9Ta3nRcQvFf_UPTRQq0)ci+Bx0>stL#}a^#52fq}aDl#Ac3*%S7ml1$_VM!|6uB+RKu%Vct@5B<+q9S{Y(%1XlQTXlM|Q(XIGW9fRijjbrh)2v5GOb=%I?p6nwEW|H<~gb4}>@X&ng9#5usGI8pVU|&kpl?0RB_euis)SAFs%G-@^ij`XhS*K;~+cEXgVolqq?TSnLP%<aHoU*{8PWQGQx3%aP7h`NV!JJRgyvw5X8oVvyFOw^(PB)<%;^r+ca-W<iAW4yDrOIG$MN<=@_JbK#9SW)U`>5H*$kEc7FPd&#Ex)cmwsW7a(}+K@BVoHKG$XZVjP4KH1_z9g(|~C=HaL7?%=mcnC7kCpV3aHtpf>_9H8a_<2RAs3+r@$ULv%wK(FLw@>fH)QJ*{$(E!xTLoFgg5o4r+5eb9+MI)`6lVpUbS6()cCg#+~AK>NaBHQ~Ru-BM!>;J9VpTW^l3QK?b5cgQpg>$ZQrVu$6mYifR#mz~y^$TYQ9azdx3#-o%RGCmFVIG)ebqQ2LrZ-+5Ir$t{n+k36a;;Pn_Ae+@NOslxyd+wF!x|&L(mq`I89y6NF+X{>!H#Zd;4$w*ju~n03p2rxb>;(re#EwvjZd7xR=rols3s;u5QP?rX$K_4l%%vcYr{=~@ITHS?W3z>JZ+c?ZwrOLnaeTzrz8@7R+dOUVHFdMZ9!0&gq3pc9DP{1(NbBK-T>W_;9iw1^PwwRQguPX*4#YOnd3tyY8jig&yx8A;*~6j)pI(E}8kCO&s}QU;TI1!#w(s81=Q&UDJ8J_HW1mazt;I>>DlY5VL=8!QyY9591#}x9o-xPmCqOyC-MC%R3wG!cX=ktkxX$D<ID7QFFR`{xvSQaycvl{EtOgiVoeEEV<LT0?kGUeQK@}D-No7YgWDXD^ry$)$m`-CbheYduE`JVo94*yg_P#tztr|x{Q%+q8@&fOv#PcuG1t*#MXlJn3jm0w1(p2eS%l;Bp@Eo^+p9!qFrDCTV1xfOLfyTnC56DP34q<I~m{FXC3wZqeFv*<4z5N3APN&OP*WSa-<0l0NQH)H6ahE=SoNzGv^PeKRq0L8>bPZBCg@<@*x)q}9mOCzW+n>?6ZOE5=5+Uv_pRKn<wB4*`2!?yBLwIj3ib+ydv2*0`Uoi&l$*i*!9U~zl-<se7U_sZ|T5=Nz=vm}bQj!le6=tfUgHXzekbOl=GCv`0DMj|~*J8eec`cDWQMjMFaj>M5Q8BOVwe~bZ{bxW`pBfG2$3~@(wetF`6PJ%!6+U!bb=b*>ktnI7h^Z%wzT7#)SXJOh_w=%S0U&OKIaEp?HNVlv<l!INQi+_w#C}~@-I9oDFgxqQ2$m$-k}BJbHyt|mFz%LQhpzFqcyssONqJOq<0;NWQ<NqA#2S4H)~E$k1NUSKt1JJh<3z4Pp%ROZa*noQsHZ2_r_v}p4q@)aQ&?F@F)T$rpqKmS1VBsHS(~^t<$2FLJUcS3Omy4Lo$3TbOBP+#XWOM-^JJ<HiRpf_UQxY~)T^&hb`-o0`1CB!ziL@}vJh5%$nsHV;_*ONjrkO126+#w6mPWSn5lvu?6pNrpZ_lLL*N<%evW<DHiaC`P!DD3jKevyVxA(f2gV<(?JIlPhc5k&!G7UD^~8`-Cvr*}qg>@sO@-tGQ?qkJj<1_BMpET9|I~Nb?G4!W$!fEU^Td@4>jS4dx2BA5Tl0sgw|p*jtD)==8LcRTdi=6F1yRaR$ZstX@@rxHr`Re1K~G%c4KNy&arcHQSf`kR2RGtkBbjrQrm4pdWvN#1q-wbAqxS9wyO9x~x&wNvOM;)wt$-#JU0eF3%S_$Vb*g{OZyt~L-Pwm9MtFHy-GRQQrvNoN{O8%lC+u)<xzSGeKb~D)j&#L7ez!yx0h2dR=+lGzoo{%#qOt3WsxZl#7ZfN{VthqD<22#Gz8LVBYIoG3RZ9LG9UL6M!ztDGPN!rNrc*otGo4E9$I~vLwUtljV!-$QFBL<WKm'}, 'build_json_twin.py': {'sha256': '16a8bbf2f5964075806612bd0208b6d706c2202156f779166979b1cff6cc14e5', 'data_b85': 'c-oazO^?$s5WVMD4Cb(oNYh<$L4hD~KwN;!!eLb^%Wa(2OJYa1v)!obe`m%?y1Vp%h?Eb{jA!1=d(P`u%ig=?Mw_KF56}%^Z_V3;G4@3n<z!IMYEv!oR*(6;w+6yN8>pRaVKff1ZQu<!wY9GDIoyV-(HpR)8S>;-2jwB`Wq_?T#s-X&72JLL_I3OUdlfUjpKYzw#)G%L+bXa%1lNasp8WK3r-~Wi2x`;orV<27P>Q@8V6|9~3qH_uQEB&ajlCqg?W_wxp&3}8fggN=ciu@%js=wq{F+>&1veVmDn75}#?zY%QR_wtk)~-9NARGWt_PU%chY$!JgzW^=8{2UWhJKBBuP@K8b;WJm=nshNC2-mOeimNaN8+!MsjbbZ5gnq`Li^ON&ayuv$d5ryOQ;xUc6&zP8@J-hP<`ZP4AGd5?1SILEN-@-osRTjvaUE`fMo9IGog8!R_FKYCk{fz-y+Qv(6WAoTE=HoeG8C891`tq`FGbcv%7Lnfzj>bKmHT@0X3U2_|}vPFDrB0JU|1iwwBP$dKYrRG7muoLbCLq^-v>oK6!(BtkCT?xFl{jhYyuHBCeNz)3r_UfmRHYCrn42MPz(VB=&Nn~Q=h|3h2zOxY-AMsO+J(`^4rIj4w-=#j_K@Hs(>=ksPg=8ea<ybxjZ**-kWdMPzJKNDjI9riFPvkw?>Kw>WB1=2(PgqpVJRo`};>Y|9UNTCVkO&0kOzt!N&AFfyFc~hMq9P-22ueo&Rv>`PeoW<YM5$m6T9~*>1X;)X11g_TUY5psvFLic}G~;}QAR>f-vIHgskuC%q@e;v`R2!v$ocsX+NTvJ'}, 'ci/mind-verify.workflow.yml': {'sha256': '9d79330cccd309b2869fd3af7c693574d70a09b98e3f57cb8f757c36665035bf', 'data_b85': 'c-oCq+iu%141Ld65a~;Lk=?XK2jpqleOTH7Yx^_|g(B0jR#|c-Dyjc|l+~s|fo_8V*%FTrdB`IxTbx0wZ6(&|b={Agos9sxXw0q0`-p+ko=+q-VFo|P30xi=jE`VktTZ)oS#F%atBu=)a)+ttTQmMOaE0a-juZ~6!73We5CO__2{4|%fpa+EXF4AJcFT~$nK%P|v_T|fTt-V#7)e~~5DJ7{$f!gZ19DQSNIM%!&Zh2Mq_^v{M+CrzWz4oafEr0PqQZ`k;TT{KI&CdhLb<lpR4$EMLg(EYt+WbZ-~@|U1!#02=lgATJ9PL{Vg!63^i~?+zZ&QBf1T5oU}8D=5QC6jHF}L<e_IbLoq>wpfT+XO0vaNgSC(FG9tXe*y>gb&Qo$vb->~1{Qn~UaY1v9`^N?~0Wqyg1<CAkSJrUFMqL(daa!^v+?LvpZ3t1N&&QsA!rvAbtps58nJM!MHz**Dt!cEdPkTeFX7s|Sx8fQ-j6PAzG>3R^tW9K{#ANNsv6fBl^j}_P2;D6P4#be2x{!8A#pkc|Wci~&DQ}&QzPYfeZW(zQBBW2x(P@zFWE~MguSKe)2(J5MpR#PH?N(aR*@*qO4Bh!lYXtW1kFR!lWiv?VMzy3Ib&zio(CCs}Hj8u04wwDe%^sNqIX#d&qDYqNQBiqs=Uy37m9`1g@yzinm75egrTcKxXIhIUpTNqkO4*q$q6DZxMHPgfUuZi@=lIHUUEj-Wg5T05pJ;KHO@@Bp$;DZC}2$Ye!g<ZQio0#S`Uy>)cu!Uw&8{P3ig%8=B*>LDXq4X`oD27zg)?hH<g|)HOiqRj{t(UI'}, 'tests/test_mind.py': {'sha256': 'c65c155b4847c9d5d2ab7912db9451632ff4f6576ec47957d7a483977bef0306', 'data_b85': 'c-rk7`)}Je`gi{o91C2eo258un{_?}Sde7b;F@$uvSA0$5NL^xx#(3<N@4{0-|zcK>SfEXwcYl^6<91$<oAA(+^cW)3z_XtM7+=A2a?Y7SrWhQQA#fl2=jfO<}CI($+^rWnI;*@XPo#UXEBLH9Ju5r4?-~^NgU4IUhlHVSuT=TFBlTe{22*2%-|Wzc{nGNjI(<Q^AQY_l33E8@rd<Fnk5fBMs)pND&m+2#809~<b4wI;ErcxCS;yu^F9I0{HaeQ=Ru#GULYh9^~sD$z?O+=Zo?G9dXmM#BzXcj>72kb$@r&2WL%O54%6l?4Ce{?@#NwIc@+7KFd|d#i>dHQAlO};NFm+cHNVS}N5#_+x#2l?0GgBOaS;OyMy3E4&;xiMsf70=QsP1~dn^Q&`}iKKLA_Q>kwk^e4N2sulbah&3;;^9K=vkcz$XG8=fY>9;-f7P5FM91djN@9-yRsy1m<UR8<cWg#KTgx#ED1|iyV0YTBQ#%&xj)x9s63%&O?vjzj8_aN&WSd;?p@=Nl!#+lI2SBpyWRJT_$m#BodS}D{>LSZ!rPQ`ds4J9RB1yN~a<OVU&b`-CSIqkz-irrYxViAjFtO+*<X{CK7)w&qF|-XWMq~<A*cv^yB5_#Vr7$Zx7!c_}}@HcSqAB#@`*j9en?eG5_`S_4kakBmVY~y*&&D-_ah>q=AYUWSConK0#{ik~O0iCdn_oUN7KNk`=M#M__sWV{m*0YPE+-U>P8;xpiC9;6Hd^X<lU9ONu-#^5fgAK#Sl{)uV_wd^<ik9M~EnhxswdT>aoD0nEx=nFlb9e5)UMmKnk(g$M%>$rEC+CQO!;fu?SZE8K}3z^2KNBvUYR!9quQhs=wK1dz%ejr)OFgQ-R?Dq541CJin9o`_gs=@W{ds3uw~-bJW+#<_*k?6();Y*>W2sNL7rw(w7Y^JV<l0Ml<CK*)I(ON)A5I`<*CfbyxW@lKft3-s+{G8!9teSG`H4HFi4#+|G+lvFS@L<mn{5hPCX>O(z6&4~G<Cua<hJillnAVg*YbZvRy2Y^yVA|%8WVEEE98d3fQR4j^9(*yHIR3=5{b2=VT{7lDowGdWB?4E;H$R!uS7hr@xL1^%jdu3VmN<WEnhzo#qN=yBdO8<)bXCVLOx0t$I*_%}_RzWFAd909t)E+0)M#q>ATPmEoj~Os)8Dup8BdyT_doXnP_K1$hK$Zz4t{$sExHJ9~h&zZCh8}dT5d~wWK!=F+uk(ram647+CON0(BRm7xskp<@0yOMG`Vk?%VKDlEKd~qcImCkp7K(uG2n@A=FPG>@w*YV>02Tyl=tTW>@b6&Yh$w<&Itdl9!5c?8x5Sre1}Gkr?7o8RgMSsM)ip$7Ce=cU@TaML!DR``n0)4w<6|;VU@H_RDy+eh@dqbmnN&2tKR-Du!B$K41B9(iq(+smV6~HKFF^-|AcPsSdW9%d=W*m>AC1H~VC`=x_dfA9xLmitY5!LYD4g(!;A+doAdO3v@!JrNSzzH$8Zw_-b?PaFRIfw=lMo05<43xT4=j_`K!ZOO@N#j({S_7Hf7CXvhAT|;1<`q{BTL08&MSZ2Ig3IQy+Pq#DB@-qMHX-f$yc~59F-(w8j4&kYqBJ!Y8_~sWx2%gVeJv(5c<4l4^i<vn(!dti}lP9DuX;JAi4)F@l>?AECo6O3t#Nk6bu+5E_gMl2tU?zd~tns0q@Y)YO<9ijn*j!U8SmOfepTZ!@WxFmFQdQufS-isyyDt2-L);_SJw&naYhlDKHdzIKxu-YtW_c^}?ouEYGQgQ=10P8EGqQq=5cn0;o8v(oriH*tKM8tSdZYAxdK1$Dg>bgKU4ToOEG@wXK&wiWrJtYHtddrgQ^9raIGwqydePTeYK^zL7FjpP`NJSWm6|N2^w-YboR-1fJ<o?_^1m*WuoAw1AdYZ9$}lthzA=GYN>Z*V7##X3mqU_q56`!Np{HS{JoHsM!&RCPjw{6td*`&*>?Cu>4Rq+!fy3JW5q`)%}MX-3Rz=LH7hT^Rc4LG1ap}?bcE=49nX^wgC&ouOunwEIWf%uZt>E-e!@ilnt=HDSkbu?2}BI60U-W<r?@!IBmeeDtserk!jAGydfMH3XoH5>5J5A5!5HTx^LHz+jRk5oq$4SB&Ut23AN!bC98^Ju9`fxxU{^CLt|M6TIj11$QQ>4oAW%Z+mO>21f!h$BGy427eM__pW*GB>_znjkRhG{>I>bNo|h7Yq1$e#R^#)q#gHwAV+eyGZ!lN~vqo6yr2hO<!9ok?AE+g(Skx%Yl!oy_8-d!zd<4-IX3It6TcSk)R%U8%AZf6cB#L_>w40>lu8^L>CwK-`pDe<r;F{!Vdu<TaM%Og5MvU4wwc!5Mug>Yo)yFGGZ|#T&E*;5PsPpEUXiGI!LxN({)unz{#M4f$4GV^jl0R3k1a}MwkBf-xDG+;fQ7kcJ6zu$<XYzDS1)`b$&E&FIQ#K^@!};02&##@qU~oY9c3lPN&wstRxjnzSrF&ZlG)SPZMZZ;2Lhsd3mjtO?bq1~q7<JdNvk*ZjWq4_Yq85w03)Wr=RaJ8}3U#e+`kz)+j>Wj?0*6#FJ{}FmdWy9N!W$io|0Mluda;qE<e%itU<<t^lLwI$k~Gw^*7pCevah7FgTvQv-X4AT?)w3o_#paK@AMBjV-5`<F-1hB+%k}9snl6<%eH=BFE>9f7V#lnsyiTGH&wCF=r3v|EH^O53pQv-)n^1dn;#HSw%+P<oAY*t@2E1=G_VQNG}_o<Yf6X@jHq)Nbtte|HIjc?@-IV74n2y`{wnSUUED!ooo~yTKjZ#=3O16jVld+h;aBAki*>X_wKFX%-t2!7K7ulV!6%B_p;QwCF|FJip{<<_B@hEDD56wae60}cJ%-l)!WPb|#OtXOwn)f`<^F8703q1G@1JZSHE$V*!b$SLFu4PlYwR9k!yWhZ4$fC)Z3Z!?%RHQeu{~<&fsUJ-R(C3$JSz@{<TY;Y1hiFNy~YwW0MEtY!@=Q^b8zS!9Ce0$a1$2ashKR|<=&_=OBmAVaE#$mr<#@L%)f`M+zGARRvnTNU6q4y^M^ve`k<K`DmlC?u-N8bpY3Q#*5j6*x{Duxfs7hHWB`nJFq}1E1!?lssr1ffQ=hnWWw+)b!T!zp$p=$ypkCG<%+Q=gDbIMY9dGYXZr+o#>x&<6mw3~gZV~R|W^yJ{@ck%xVBweTI2zlO>)S15Wng4rV?SMgJp1|d_Qru+#lqxn+}PfS8RKmj*VD^BUs16n0lh(~<oRWpM!@^^?)*B&Z@_)P{igz4HcK-wLe*~G8ZEa!Y!wB;yO%cs0#5>|&~{@B`qg^MMa6AqUsF{dXscrlGbRfNDG}d>YizFdGO}luEjQRjd><!|v3JksyC;ElRq93wbi^}O$1};H#KRsa=NLJ|Fxk$x4L=0<kxR@XUXR88EWxDyJ49>9segBk|AW=TTL|F4Czl^c$=s3zd;uX2Acx>zkgWM%64!u;lDUY*1q&VA+YJGv1NwF<0=ETHFW4rr;ngaMm#mu0+EU_Acq@ZdwxV~P;jN5}I|xjJSoD;|TMnvXLJv^07ae4|g4&^_?`#)!Culmrb(I(n3RUNYfN`m%{2UV6jc3g*szG-wS{l}D;gnKg*56u1(DGrA(H~aN&@2wgL3#Gr+K8)b9S_UNb~X81ytfP&xf*uDBIYs@{STi%@`<19$6!rQg>)tv6LB{<EtpP#Q(Ea@NS@8pOXtizZ752EK*00t1+lf|syDPt!7j*k>odEiZr7f+ecq{C<9g7xr*3OW&|Ethwg9_+YuH`e=0KA6$`gS~fV-Urv@p;C?iL=s`D`rfk3s0k)#>|>*W~iz=JMqB^nG>w&<=U}j-{vWe0mU-%+ZL7dF5@)UGhYL_c6B&dgkh=HiIs4bXjC?M`LN!pKEPZ85Gh3f<h*giRrstExTQ_UiGB?RumcUXesI%5La>5YTjz7?l@o&#kcG8le5cnH&Wee?Tg*yb)EZTrJ*h?n+nF&Z|kx+<lcRC0Bi8!)valmJi2pD;Z~JCZRw+52Em0S(GE}z(cuwpWl%z@QlzDNtvfs*wHMAwUsX4;+82>q!bbyDSx&m4kU5yFwW-vFl(v#wt?4B}tZao_aLwf{^ppuL_i+1L05kTx9?rteuve?^Vt?DZiQOmu3^E!~mkR4zJ`;C%4A9)|v8$qCM*(!#4dX`q(Ra?b$G1*Qo3JfAu0}r^Vrhho+vC0xz#3=Asb-zsC)Glb?SZ`+6BKHraw}_GMNYcy%6d1-5UPipg`d6tMBZHVL5Y2>lW>!XpyVzv0pTfFl;(4li9+$fcSu6z+HDh2IiGf4O)ft#bgnJX<s5)^&w1+RPq`{n8e4TZzIB@WqWP>rTvtx(PEuFN_FBC@|MBOW^E0}7mIk$@-0B$h7YgkUTuke(7;qQ@6O7{jqoRy~e!j@jC5XA#X9_#$t2_@4+w<@eAN9Nl0=4H+?KIW>GaR*mlu05*K0iLRd;bH%ivcq'}}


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
