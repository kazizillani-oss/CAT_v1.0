"""Auto-extracted true-color mascot sprites (9 expressions + 9 directional poses).

Zero runtime PIL dependency; works instantly and offline in every terminal.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SpriteEntry = Tuple[Dict[str, str], Tuple[str, ...]]

CAT_SHEET_HERO: Dict[str, SpriteEntry] = {
    'happy': ({'A': '#301000', 'B': '#d09070', 'C': '#c0a070', 'D': '#ffa090', 'E': '#f09070', 'F': '#e0b070', 'G': '#e0b080', 'H': '#f0c080', 'I': '#c09060', 'J': '#ffb080', 'K': '#ffc090', 'L': '#ffd0a0', 'M': '#ffc080', 'N': '#201000', 'O': '#ffe0b0', 'P': '#e0b090', 'Q': '#ffd0b0', 'R': '#d0b090', 'S': '#f0b080', 'T': '#c0a080', 'U': '#d0c090', 'V': '#e0c0a0', 'W': '#d0a080', 'X': '#e0a070', 'Y': '#f0d0b0', 'Z': '#f0a070', 'a': '#f0c090', 'b': '#f0c0a0', 'c': '#c09050', 'd': '#e0a060', 'e': '#e0c090', 'f': '#c08050', 'g': '#d0b080', 'h': '#f0a060', 'i': '#f0d0a0', 'j': '#d08050', 'k': '#101000', 'l': '#b09070'}, (' ABC    CBA ', ' ADEFGHFEDA ', ' IDJKLLKMDI ', ' NJKLOOLKJN ', ' AHPPQQRPMA ', ' ISTTUVTWMI ', ' NXWYYYYWZN ', '  NIGabPIN  ', '   cdebXfgN ', '  NhHiiKddN ', '   jSGHSjN  ', '   kTTRlN   ')),
    'love': ({'A': '#f02020', 'B': '#f03030', 'C': '#301000', 'D': '#201000', 'E': '#f0a080', 'F': '#f09070', 'G': '#e0b070', 'H': '#d0a070', 'I': '#f0a070', 'J': '#ffa090', 'K': '#ffa080', 'L': '#ffc080', 'M': '#ffd090', 'N': '#ffd0a0', 'O': '#ffb080', 'P': '#ffe0b0', 'Q': '#d0b080', 'R': '#100000', 'S': '#e0b080', 'T': '#f0b070', 'U': '#e0a080', 'V': '#e0c0a0', 'W': '#e0a090', 'X': '#f0b080', 'Y': '#c08050', 'Z': '#e0a070', 'a': '#f0c0a0', 'b': '#f0d0a0', 'c': '#f0d0b0', 'd': '#e09060', 'e': '#e0b090', 'f': '#e0a060', 'g': '#c09050', 'h': '#c08040', 'i': '#f0c090', 'j': '#d08040', 'k': '#c09070', 'l': '#c0a080', 'm': '#c09060'}, ('     AB     ', '  CD    DC  ', '  EFGHHGIJ  ', ' DJKLMNLOJC ', '  ILNPPNLI  ', '  GQRNNRST  ', ' DTUVVVVWXD ', '  YZabcaUY  ', '   DdeefDD  ', '   gTccXfH  ', '   hGXiZjD  ', '   DklemD   ')),
    'sparkle': ({'A': '#ffd010', 'B': '#ffe010', 'C': '#301000', 'D': '#d09060', 'E': '#f0a080', 'F': '#c0a070', 'G': '#201000', 'H': '#f0b080', 'I': '#e09070', 'J': '#e0a080', 'K': '#ff9080', 'L': '#ffc080', 'M': '#ffc090', 'N': '#ffb090', 'O': '#d09070', 'P': '#ffd0b0', 'Q': '#ffe0b0', 'R': '#ffd0a0', 'S': '#f0a070', 'T': '#d0a060', 'U': '#f0c080', 'V': '#c0a080', 'W': '#d0b090', 'X': '#e0c090', 'Y': '#e0a070', 'Z': '#f0b070', 'a': '#d0a080', 'b': '#e0b090', 'c': '#e0c0a0', 'd': '#d0c0a0', 'e': '#f0c0a0', 'f': '#f0d0b0', 'g': '#f0d0a0', 'h': '#c08060', 'i': '#e0b080', 'j': '#e0a060', 'k': '#c09050', 'l': '#f0a060', 'm': '#d0a070', 'n': '#c08040', 'o': '#f0c090', 'p': '#d08050', 'q': '#b08060', 'r': '#c09070'}, ('     AB     ', '    A  A C  ', '  DEFCGCHI  ', '  JKLMMLEN  ', '  OLMPQRLS  ', '  TUVPPWXY  ', '  ZabcdWaHG ', '  GYeffgJh  ', '   GDibjGG  ', '   klefHjm  ', '   njoHZpG  ', '    qbVrG   ')),
    'surprised': ({'A': '#d09070', 'B': '#c0a070', 'C': '#201000', 'D': '#301000', 'E': '#ffa090', 'F': '#f09070', 'G': '#e0b070', 'H': '#f0a070', 'I': '#ffb080', 'J': '#ffc080', 'K': '#ffc090', 'L': '#ffd090', 'M': '#c09060', 'N': '#f0b080', 'O': '#e0c090', 'P': '#ffd0b0', 'Q': '#ffe0b0', 'R': '#e0c0a0', 'S': '#f0c080', 'T': '#100000', 'U': '#101010', 'V': '#ffd0a0', 'W': '#101000', 'X': '#f0c0a0', 'Y': '#d0a080', 'Z': '#f0d0b0', 'a': '#e0b0a0', 'b': '#f0a080', 'c': '#f0c090', 'd': '#d09060', 'e': '#b08040', 'f': '#e09050', 'g': '#e0b090', 'h': '#e0a060', 'i': '#d0b080', 'j': '#f0d0a0', 'k': '#f0b070', 'l': '#c08050', 'm': '#d08050', 'n': '#c09070', 'o': '#c0a080', 'p': '#d0b090', 'q': '#b09070'}, ('  AB    CAD ', ' CEFGGGGHED ', ' CEIJKLJJEM ', ' CINOPQRSIC ', ' CSTUVPUWJD ', ' MSCWXXWCJM ', ' CHYZaaZYbC ', '  CMcXXcdC  ', '   efgOhCi  ', '   hSZjShkC ', '   lkNNkmC  ', '   WnopqC   ')),
    'stars': ({'A': '#301000', 'B': '#d09070', 'C': '#d0a070', 'D': '#c0a070', 'E': '#201000', 'F': '#ffa090', 'G': '#f09070', 'H': '#e0b070', 'I': '#f0c080', 'J': '#c09060', 'K': '#ffc080', 'L': '#ffc090', 'M': '#ffd0a0', 'N': '#ffb080', 'O': '#e0b080', 'P': '#e0c090', 'Q': '#ffe0b0', 'R': '#f0b080', 'S': '#ffe010', 'T': '#ffe020', 'U': '#f0d0a0', 'V': '#ffe000', 'W': '#e0c0a0', 'X': '#101000', 'Y': '#d09060', 'Z': '#f0a070', 'a': '#d0a080', 'b': '#f0d0b0', 'c': '#501010', 'd': '#f0a080', 'e': '#f0c090', 'f': '#e0b090', 'g': '#f0b0a0', 'h': '#c08050', 'i': '#e0a060', 'j': '#f0a060', 'k': '#d08050', 'l': '#f0b070', 'm': '#c0a080', 'n': '#d0b090', 'o': '#b09060'}, (' ABC    DBE ', ' AFGHIIHGFJ ', ' JFKLMMLKFJ ', ' ANOPQQPONA ', ' ERSTUUTSKA ', ' JREVPWXELY ', ' EZabccbadE ', '  EJefgeJE  ', '   hiPPiha  ', '   jIbUIijE ', '   kROIlkE  ', '   XDmnoE   ')),
    'blush': ({'A': '#d09060', 'B': '#c0a070', 'C': '#301000', 'D': '#d09070', 'E': '#201000', 'F': '#ffa090', 'G': '#f09070', 'H': '#e0b070', 'I': '#f0b070', 'J': '#e0a070', 'K': '#f0a070', 'L': '#c09060', 'M': '#ffb080', 'N': '#ffc080', 'O': '#ffc090', 'P': '#f0b080', 'Q': '#f0c080', 'R': '#ffc0a0', 'S': '#ffd0b0', 'T': '#ffe0b0', 'U': '#ffd0a0', 'V': '#e0c090', 'W': '#c09050', 'X': '#100000', 'Y': '#f0c0a0', 'Z': '#e08070', 'a': '#e0c0a0', 'b': '#d0b0a0', 'c': '#e08080', 'd': '#f0a080', 'e': '#f0c090', 'f': '#d0a070', 'g': '#e09050', 'h': '#e0b090', 'i': '#e0a060', 'j': '#c08040', 'k': '#d0a080', 'l': '#f0d0a0', 'm': '#f0d0b0', 'n': '#f0a060', 'o': '#c08050', 'p': '#d09050', 'q': '#b07040', 'r': '#c09070', 's': '#c0a080'}, ('  AB    CDC ', ' EFGHHIJKFL ', ' CFMNOONNFA ', ' EPQRSTUNME ', ' EIVVSSVVQE ', ' WIXXYYXXQA ', ' EGZYabScdE ', '  EAeYYYfE  ', '   Eghhijk  ', '   iQlmQniE ', '   oIPPPpq  ', '   ErssrE   ')),
    'sleepy': ({'A': '#0060d0', 'B': '#301000', 'C': '#c0a070', 'D': '#201020', 'E': '#c09060', 'F': '#f0a080', 'G': '#f09070', 'H': '#e0b070', 'I': '#d0a060', 'J': '#c0a060', 'K': '#f0a070', 'L': '#ffa090', 'M': '#ffa080', 'N': '#f0c080', 'O': '#ffc080', 'P': '#e0a070', 'Q': '#f0b070', 'R': '#ffd0a0', 'S': '#ffc090', 'T': '#201000', 'U': '#e0a060', 'V': '#f0b080', 'W': '#f0c090', 'X': '#ffd0b0', 'Y': '#f0a060', 'Z': '#c09070', 'a': '#100000', 'b': '#d0a070', 'c': '#c08050', 'd': '#d09080', 'e': '#e0c090', 'f': '#e0c0a0', 'g': '#e0b090', 'h': '#e09060', 'i': '#e0b080', 'j': '#b08050', 'k': '#c09050', 'l': '#f0c0a0', 'm': '#f0d0a0', 'n': '#e09050', 'o': '#c08040', 'p': '#d08050', 'q': '#b07040', 'r': '#d0b080', 's': '#c0a080'}, ('        A   ', '  BC  AADE  ', '  FGHEIJKLB ', ' BLMNOOOFLB ', '  PQNRRSOMT ', '  UVWRXRNQ  ', ' TYZaWWCbQT ', '  cdeffgdh  ', '   TUigPjT  ', '   kUlmVnQ  ', '   oUViQpq  ', '   TErsZT   ')),
    'dizzy': ({'A': '#301000', 'B': '#d09060', 'C': '#c0a070', 'D': '#201000', 'E': '#d09070', 'F': '#ffa090', 'G': '#f09070', 'H': '#e0b070', 'I': '#e0a070', 'J': '#f0a070', 'K': '#c09060', 'L': '#ffb080', 'M': '#ffc080', 'N': '#ffc090', 'O': '#f0c080', 'P': '#ffd0a0', 'Q': '#ffd0b0', 'R': '#ffe0b0', 'S': '#f0b070', 'T': '#101000', 'U': '#100000', 'V': '#e0b080', 'W': '#f0d0a0', 'X': '#f0a080', 'Y': '#c09080', 'Z': '#e0c0a0', 'a': '#d0b090', 'b': '#d0a070', 'c': '#f0c090', 'd': '#f0c0a0', 'e': '#c08040', 'f': '#e09060', 'g': '#e0b090', 'h': '#e0a060', 'i': '#d0a080', 'j': '#f0a060', 'k': '#c08050', 'l': '#f0b080', 'm': '#d08050', 'n': '#b07040', 'o': '#c09070', 'p': '#b09060'}, (' ABC    DED ', ' DFGHHHIJFK ', ' KFLMNNMLFB ', ' DLOPQRPNLK ', ' DSTTQQUUOA ', ' KVUUPWTUOB ', ' DXYZaaZYXD ', '  DbcdWdID  ', '   efgghDi  ', '   jOWdOhjD ', '   klVlSmn  ', '   DoYapD   ')),
    'laugh': ({'A': '#301000', 'B': '#d09070', 'C': '#c0a070', 'D': '#201000', 'E': '#c09060', 'F': '#ffa090', 'G': '#f09070', 'H': '#e0b070', 'I': '#f0c080', 'J': '#f0a070', 'K': '#ffc080', 'L': '#ffd0a0', 'M': '#ffc090', 'N': '#f0b080', 'O': '#ffd0b0', 'P': '#ffe0b0', 'Q': '#ffb080', 'R': '#f0b070', 'S': '#c0a080', 'T': '#000000', 'U': '#c09050', 'V': '#d0a080', 'W': '#d0b090', 'X': '#e0c090', 'Y': '#e0c0a0', 'Z': '#d09060', 'a': '#e0a070', 'b': '#f0d0b0', 'c': '#501010', 'd': '#f0a080', 'e': '#d0a070', 'f': '#f0c0a0', 'g': '#f0b090', 'h': '#c08040', 'i': '#e09060', 'j': '#e0b090', 'k': '#e0a060', 'l': '#c08050', 'm': '#d0b080', 'n': '#f0d0a0', 'o': '#f0a060', 'p': '#d09050', 'q': '#b06030', 'r': '#c09070', 's': '#b09070'}, (' ABC DD CBA ', ' EFGHIIHJFE ', ' EFKKLLMMFE ', ' DNILOPLMQD ', ' DRSTLOSSID ', ' UNVWXYWVNZ ', ' DaVbccbVdD ', '  DefggfeD  ', '   hijjklm  ', '   kIfnIokD ', '   lRNNNpq  ', '   DrSSsD   ')),
}

CAT_SHEET_MINI: Dict[str, SpriteEntry] = {
    'happy': ({'A': '#d09070', 'B': '#d0a070', 'C': '#201000', 'D': '#f0a080', 'E': '#ffb080', 'F': '#ffc090', 'G': '#ffd090', 'H': '#e0a070', 'I': '#ffd0b0', 'J': '#ffd0a0', 'K': '#f0b080', 'L': '#c0a080', 'M': '#d0b090', 'N': '#e0c090', 'O': '#d09060', 'P': '#e0b090', 'Q': '#f0d0b0', 'R': '#c08050', 'S': '#e0b080', 'T': '#f0a060', 'U': '#f0c090', 'V': '#f0a070', 'W': '#b08050', 'X': '#d0b080', 'Y': '#b07050'}, (' ABCCBA ', ' DEFGED ', ' HFIIJH ', ' KLMNLK ', ' OPQQPO ', '  RSPRC ', '  TUUVR ', '  WXPY  ')),
    'love': ({'A': '#f02020', 'B': '#f03030', 'C': '#d09070', 'D': '#e0a070', 'E': '#d0a060', 'F': '#e09070', 'G': '#ffb080', 'H': '#ffd0a0', 'I': '#ffc080', 'J': '#e0b080', 'K': '#f0c0a0', 'L': '#d0a070', 'M': '#d09060', 'N': '#e0b090', 'O': '#e0c0a0', 'P': '#c09060', 'Q': '#f0c090', 'R': '#201000', 'S': '#d09050', 'T': '#e0a060', 'U': '#b07040', 'V': '#d0b080'}, ('   AB   ', ' CDEEDF ', ' FGHHIF ', ' EJKKJL ', ' MNOONE ', '  PNQPR ', '  SQKTM ', '  UVJU  ')),
    'sparkle': ({'A': '#ffd010', 'B': '#c08060', 'C': '#e0a070', 'D': '#301000', 'E': '#201000', 'F': '#d0a070', 'G': '#d09060', 'H': '#e09070', 'I': '#ffb080', 'J': '#ffc090', 'K': '#ffd090', 'L': '#e09080', 'M': '#e0b080', 'N': '#f0d0a0', 'O': '#f0d0b0', 'P': '#e0b090', 'Q': '#d0a060', 'R': '#d0a080', 'S': '#e0c0a0', 'T': '#c09060', 'U': '#f0c090', 'V': '#d09050', 'W': '#f0c0a0', 'X': '#e0a060', 'Y': '#b07050', 'Z': '#d0b080', 'a': '#b07040'}, ('   AA   ', ' BCDEFG ', ' HIJKIL ', ' GMNOPQ ', ' GRSSPQ ', '  TPUTE ', '  VUWXQ ', '  YMZa  ')),
    'surprised': ({'A': '#d09060', 'B': '#d0a070', 'C': '#201000', 'D': '#d09070', 'E': '#f0a080', 'F': '#ffb080', 'G': '#ffc080', 'H': '#ffc090', 'I': '#ffa090', 'J': '#e0a070', 'K': '#c09070', 'L': '#f0d0a0', 'M': '#c0a070', 'N': '#f0b080', 'O': '#101000', 'P': '#e0b090', 'Q': '#e0c0a0', 'R': '#f0c0a0', 'S': '#c08050', 'T': '#e0b080', 'U': '#e0a060', 'V': '#f0c090', 'W': '#d09050', 'X': '#b08050', 'Y': '#d0b080', 'Z': '#b07040'}, (' ABCCBD ', ' EFGHFI ', ' JKLLMJ ', ' NOOOON ', ' APQRPA ', '  STPSC ', '  UVVUW ', '  XYPZ  ')),
    'stars': ({'A': '#d09070', 'B': '#d0a070', 'C': '#201000', 'D': '#f0a080', 'E': '#ffb080', 'F': '#ffc090', 'G': '#ffa080', 'H': '#e0a070', 'I': '#101010', 'J': '#e0c0a0', 'K': '#f0b080', 'L': '#ffe010', 'M': '#c0a070', 'N': '#c0a080', 'O': '#f0c080', 'P': '#d09060', 'Q': '#e0b090', 'R': '#d0a080', 'S': '#c09050', 'T': '#e0c090', 'U': '#c08050', 'V': '#f0a060', 'W': '#f0c0a0', 'X': '#f0c090', 'Y': '#e0a060', 'Z': '#d09050', 'a': '#b08050', 'b': '#d0b080', 'c': '#b07050'}, (' ABCCBA ', ' DEFFEG ', ' HIJJIH ', ' KLMNLO ', ' PQRRQP ', '  SQTUC ', '  VWXYZ ', '  abQc  ')),
    'blush': ({'A': '#d08060', 'B': '#d0a070', 'C': '#201000', 'D': '#d09070', 'E': '#f0a080', 'F': '#f0b080', 'G': '#ffc080', 'H': '#ffb080', 'I': '#ffa080', 'J': '#e0a060', 'K': '#f0c080', 'L': '#ffd0b0', 'M': '#ffc090', 'N': '#e0a070', 'O': '#f0b070', 'P': '#c09070', 'Q': '#e0b090', 'R': '#e0c090', 'S': '#100000', 'T': '#d09060', 'U': '#e0a080', 'V': '#f0c0a0', 'W': '#e0c0a0', 'X': '#e0a090', 'Y': '#c08050', 'Z': '#e0b080', 'a': '#c09050', 'b': '#f0c090', 'c': '#b08050'}, (' ABCCBD ', ' EFGGHI ', ' JKLLMN ', ' OPQRSF ', ' TUVWXT ', '  YZQaC ', '  JbVOY ', '  CZZc  ')),
    'sleepy': ({'A': '#0060d0', 'B': '#d09070', 'C': '#f0a070', 'D': '#d0a060', 'E': '#202030', 'F': '#e0a070', 'G': '#e09070', 'H': '#f0b080', 'I': '#ffc080', 'J': '#ffc090', 'K': '#ffb080', 'L': '#d09060', 'M': '#f0c080', 'N': '#ffd0a0', 'O': '#e0a060', 'P': '#c09070', 'Q': '#e0b090', 'R': '#e0c090', 'S': '#c0a070', 'T': '#c09060', 'U': '#e0b080', 'V': '#201000', 'W': '#d09050', 'X': '#f0c090', 'Y': '#b07050', 'Z': '#d0b080'}, ('     A  ', ' BCDEFG ', ' GHIJKG ', ' LMNNMO ', ' LPQRSO ', '  TUQTV ', '  WXXOL ', '  YZZY  ')),
    'dizzy': ({'A': '#d09070', 'B': '#d0a070', 'C': '#201000', 'D': '#e09070', 'E': '#ffa090', 'F': '#f0b080', 'G': '#ffc080', 'H': '#e0a070', 'I': '#d0a080', 'J': '#f0d0a0', 'K': '#f0d0b0', 'L': '#d0b080', 'M': '#f0b070', 'N': '#101000', 'O': '#e09060', 'P': '#e0c0a0', 'Q': '#d09050', 'R': '#e0b090', 'S': '#c09060', 'T': '#f0a060', 'U': '#f0c090', 'V': '#e0a060', 'W': '#b08050', 'X': '#b07050'}, (' ABCCBD ', ' EFGGFE ', ' HIJKLM ', ' MNLLNF ', ' OIPPIH ', '  QRRSC ', '  TUUVQ ', '  WIRX  ')),
    'laugh': ({'A': '#d09070', 'B': '#d0a070', 'C': '#201000', 'D': '#301000', 'E': '#e09070', 'F': '#ffa080', 'G': '#f0b080', 'H': '#ffc090', 'I': '#e0a070', 'J': '#ffd0b0', 'K': '#ffd0a0', 'L': '#f0b070', 'M': '#100000', 'N': '#d0b090', 'O': '#d09060', 'P': '#e0b090', 'Q': '#d09080', 'R': '#c08050', 'S': '#e0b080', 'T': '#d09050', 'U': '#e0a060', 'V': '#f0c090', 'W': '#f0a070', 'X': '#d0b080', 'Y': '#b08050'}, (' ABCDBE ', ' FGHHGF ', ' IHJJKI ', ' LMNNMG ', ' OPQQPO ', '  RSPTC ', '  UVVWR ', '  CXXY  ')),
}

CAT_POSE_HERO: Dict[str, SpriteEntry] = {
    'up_left': ({'A': '#c09060', 'B': '#201000', 'C': '#201010', 'D': '#ffa090', 'E': '#f0b070', 'F': '#c09070', 'G': '#ffd0a0', 'H': '#ffd090', 'I': '#ffc080', 'J': '#e0b070', 'K': '#f0a080', 'L': '#101010', 'M': '#ffe0b0', 'N': '#ffb080', 'O': '#d0a060', 'P': '#100000', 'Q': '#ffd0b0', 'R': '#ffa080', 'S': '#f0d0b0', 'T': '#101000', 'U': '#f0c070', 'V': '#e0a060', 'W': '#e0c090', 'X': '#ffe0c0', 'Y': '#d0c0a0', 'Z': '#f0c0a0', 'a': '#ffc0a0', 'b': '#d0a080', 'c': '#f0b090', 'd': '#f0b080', 'e': '#f0a060', 'f': '#c08050', 'g': '#e0b080', 'h': '#e0b090', 'i': '#e09050', 'j': '#c08040', 'k': '#e0c080', 'l': '#d0a070', 'm': '#f0d0a0', 'n': '#f0c080', 'o': '#f0b060', 'p': '#d09060', 'q': '#f0c090', 'r': '#e09060', 's': '#d0b080', 't': '#c0a080'}, ('    AB      ', '   CDEB CC  ', '   FGHIJKDA ', '  BLMMGINDO ', '  CPQPPHIRB ', ' CSCMTTGUV  ', '  WSXYZaEO  ', '  BbZWcdef  ', '   BghVijBk ', '   lmQneoip ', '   BnqqrefB ', '   TstbBl   ')),
    'up': ({'A': '#d09070', 'B': '#201010', 'C': '#d0a070', 'D': '#301010', 'E': '#201000', 'F': '#ffa090', 'G': '#f0a070', 'H': '#e0b070', 'I': '#e0c080', 'J': '#d0b070', 'K': '#f0b070', 'L': '#c09060', 'M': '#ffc090', 'N': '#ffd0a0', 'O': '#ffe0b0', 'P': '#ff9090', 'Q': '#ffb080', 'R': '#100000', 'S': '#101010', 'T': '#ffd0b0', 'U': '#d09060', 'V': '#ffc080', 'W': '#101000', 'X': '#d0c0a0', 'Y': '#f0b090', 'Z': '#d0b0a0', 'a': '#e0d0b0', 'b': '#f0d0b0', 'c': '#f0b0a0', 'd': '#d0a060', 'e': '#f0c090', 'f': '#f0c0a0', 'g': '#f0d0a0', 'h': '#f0b080', 'i': '#c08050', 'j': '#e0b080', 'k': '#e0b090', 'l': '#e0a060', 'm': '#c08040', 'n': '#f0a060', 'o': '#f0c080', 'p': '#f0b060', 'q': '#e09050', 'r': '#d08050', 's': '#d09050', 't': '#c07040', 'u': '#c0a080', 'v': '#d0b080', 'w': '#c0a070'}, ('  AB    BCD ', ' EFGHIIJKFA ', ' LFMNOONMPA ', ' EQRSTTSRQU ', ' EVEWXXWEME ', ' LYZabbbZcd ', ' EGefbbgehL ', '  iUjjkjUi  ', '   ileflmCB ', '   nobbMpqL ', '   rohoost  ', '   WuuvwW   ')),
    'up_right': ({'A': '#201000', 'B': '#201010', 'C': '#f0b070', 'D': '#ff9090', 'E': '#c09060', 'F': '#ffa090', 'G': '#f0a080', 'H': '#e0b070', 'I': '#ffd080', 'J': '#ffd0a0', 'K': '#ffc090', 'L': '#d0a070', 'M': '#ffa080', 'N': '#ffc080', 'O': '#ffe0b0', 'P': '#101000', 'Q': '#d09060', 'R': '#ff9080', 'S': '#100000', 'T': '#000000', 'U': '#ffd0b0', 'V': '#202010', 'W': '#e0c0a0', 'X': '#e0a060', 'Y': '#f0c0a0', 'Z': '#d0b0a0', 'a': '#f0d0b0', 'b': '#d0b080', 'c': '#d09050', 'd': '#f0a060', 'e': '#f0b080', 'f': '#e0c090', 'g': '#d0a080', 'h': '#c08050', 'i': '#e09050', 'j': '#e0a070', 'k': '#e0b080', 'l': '#f0b060', 'm': '#f0c080', 'n': '#ffe0c0', 'o': '#f0c090', 'p': '#e0b090', 'q': '#c09070', 'r': '#d0b090'}, ('      AB    ', '  AB ACD    ', ' EFGHIJKB   ', ' LFMNJOOP   ', ' QRNKSTUPB  ', ' ACCJAPOVW  ', '  XCKYZUab  ', '  cdeefYg   ', '   hijkkA   ', ' AEldmnJA   ', ' AiXXKkoB   ', '  AQApqr    ')),
    'left': ({'A': '#201000', 'B': '#d09070', 'C': '#c09060', 'D': '#e0a070', 'E': '#ffa090', 'F': '#e0b080', 'G': '#e0b070', 'H': '#ffc090', 'I': '#ffa080', 'J': '#e0a060', 'K': '#e0c090', 'L': '#ffd0a0', 'M': '#ffc080', 'N': '#f0b080', 'O': '#f0a050', 'P': '#d0a060', 'Q': '#d0b090', 'R': '#101000', 'S': '#ffd090', 'T': '#f0c080', 'U': '#e09050', 'V': '#f0b060', 'W': '#201010', 'X': '#100000', 'Y': '#f0b070', 'Z': '#f0a060', 'a': '#e0c0a0', 'b': '#e0b0a0', 'c': '#ffc0a0', 'd': '#d0a080', 'e': '#e0b090', 'f': '#f0c090', 'g': '#b07040', 'h': '#d0a070', 'i': '#ffe0c0', 'j': '#d08040', 'k': '#c08040', 'l': '#c0a080', 'm': '#b08060'}, ('    AB      ', '   CDEF     ', '   GHIHJA   ', '  KLMMNOP   ', '  QRSMTUVA  ', ' WXRLTYZZA  ', ' WabcTZZZAW ', '  defNJUgCe ', '   AKDUUAJP ', '   hifYZYjk ', '   hFSJJZA  ', '   lleAmC   ')),
    'center': ({'A': '#201000', 'B': '#d09070', 'C': '#c0a070', 'D': '#201010', 'E': '#301000', 'F': '#ffa090', 'G': '#f0a070', 'H': '#f0c080', 'I': '#e0b080', 'J': '#c09060', 'K': '#ff9090', 'L': '#ffc080', 'M': '#ffd0a0', 'N': '#ffc090', 'O': '#d09060', 'P': '#f0b080', 'Q': '#ffe0b0', 'R': '#ffb080', 'S': '#101000', 'T': '#ffd0b0', 'U': '#000000', 'V': '#c0a080', 'W': '#100000', 'X': '#f0d0a0', 'Y': '#e0b0a0', 'Z': '#d0c0a0', 'a': '#d0b090', 'b': '#d0a070', 'c': '#f0c090', 'd': '#f0c0a0', 'e': '#b08040', 'f': '#e09060', 'g': '#e0b090', 'h': '#e0a060', 'i': '#d0b080', 'j': '#f0d0b0', 'k': '#c08050', 'l': '#d09050', 'm': '#b07040', 'n': '#d0a080', 'o': '#c09070'}, (' ABC    CBD ', ' EFGHHHIGFJ ', ' JKLLMMNLKO ', ' APHMQQMNRA ', ' AHCSTTUVLA ', ' AHAWXXWAHJ ', ' APYZaZaYPA ', '  AbcddcbD  ', '   efgghei  ', '   hHjjHhhA ', '   kPPHPlm  ', '   SCnaoS   ')),
    'right': ({'A': '#201000', 'B': '#d09070', 'C': '#f0c080', 'D': '#ffa090', 'E': '#d0a060', 'F': '#f0b070', 'G': '#ffb090', 'H': '#d0b070', 'I': '#e0a060', 'J': '#f0a060', 'K': '#ffa080', 'L': '#ffc090', 'M': '#ffc080', 'N': '#ffd0a0', 'O': '#d0b090', 'P': '#f0b060', 'Q': '#e09050', 'R': '#101000', 'S': '#e0c0a0', 'T': '#f0c0a0', 'U': '#100000', 'V': '#201010', 'W': '#f0c090', 'X': '#ffc0a0', 'Y': '#d0a090', 'Z': '#e0c0b0', 'a': '#d0b080', 'b': '#c08040', 'c': '#f0b080', 'd': '#f0b090', 'e': '#e0b090', 'f': '#d08040', 'g': '#d09050', 'h': '#e0a070', 'i': '#b08060', 'j': '#c08050', 'k': '#e08040', 'l': '#ffe0c0', 'm': '#d0a070', 'n': '#301000', 'o': '#ffd090', 'p': '#e0b080', 'q': '#c09060', 'r': '#e0c090', 's': '#c0a070', 't': '#c0a080'}, ('     AB     ', '    ACDEA   ', '   AFGDCH   ', '   IJKLMNO  ', '  APQCMNRS  ', '  AJPFCTUUV ', '  AJJFWXYZV ', ' aAbQIcdeO  ', ' EQAfghei   ', ' jkJJFWlm   ', '  nJIIopm   ', '   jqArst   ')),
    'down_left': ({'A': '#201000', 'B': '#d0b080', 'C': '#c0a070', 'D': '#d08060', 'E': '#ff9080', 'F': '#ffc080', 'G': '#f0b070', 'H': '#ffc070', 'I': '#e0a060', 'J': '#c08060', 'K': '#ffa080', 'L': '#f0c080', 'M': '#ffb070', 'N': '#f0c070', 'O': '#ffd090', 'P': '#e0b080', 'Q': '#c09060', 'R': '#ffc090', 'S': '#f0b080', 'T': '#f09070', 'U': '#f0c090', 'V': '#ffd0a0', 'W': '#ffd0b0', 'X': '#f0a080', 'Y': '#ff9090', 'Z': '#c0a080', 'a': '#e0c090', 'b': '#101000', 'c': '#100000', 'd': '#f0b060', 'e': '#f0a060', 'f': '#201010', 'g': '#c0b090', 'h': '#000000', 'i': '#f0a070', 'j': '#e0a050', 'k': '#f0d0b0', 'l': '#e0b090', 'm': '#f0b090', 'n': '#d0a080', 'o': '#e09050', 'p': '#c09050', 'q': '#d09050', 'r': '#e09060', 's': '#c08050', 't': '#d0b090'}, ('  ABCAA     ', '  DEFGHIA   ', '  JKLFMNOPA ', '  QOORFSTEQ ', ' AUVWVFFXYQ ', ' AZaWVUSSXA ', '  bcVcZLdeA ', '  fgUhcUijA ', '   CkflmIA  ', '   dIPnIop  ', '   qIUUSrs  ', '    AtCQQ   ')),
    'down': ({'A': '#201010', 'B': '#201000', 'C': '#c09060', 'D': '#d0b080', 'E': '#f0d090', 'F': '#ffc070', 'G': '#ffb070', 'H': '#f0c090', 'I': '#e09060', 'J': '#f09070', 'K': '#f0b080', 'L': '#ffc080', 'M': '#e09070', 'N': '#f09080', 'O': '#f0c080', 'P': '#ffd090', 'Q': '#ffc090', 'R': '#c08050', 'S': '#ffd0a0', 'T': '#c09050', 'U': '#f0b070', 'V': '#f0c0a0', 'W': '#100000', 'X': '#d0a080', 'Y': '#f0d0a0', 'Z': '#e0b080', 'a': '#101000', 'b': '#000000', 'c': '#c08060', 'd': '#e0c0a0', 'e': '#e09050', 'f': '#e0a070', 'g': '#e0b090', 'h': '#e0c090', 'i': '#c09070', 'j': '#c0a080'}, ('   ABCCB    ', ' ADEFGGFHDA ', ' IJKLLLLKJM ', ' INOOPQLONI ', ' RKKHSSQOKB ', ' TUOVSSVHUB ', ' TKWXYYXWKT ', ' BZabOObaZB ', '  AcBddACA  ', '  BefggfeA  ', '  BeUhhKeB  ', '   aijjia   ')),
    'down_right': ({'A': '#301000', 'B': '#201000', 'C': '#d0a080', 'D': '#201010', 'E': '#e0a060', 'F': '#ffc080', 'G': '#f0b070', 'H': '#ff9080', 'I': '#d09060', 'J': '#d0b080', 'K': '#ffd0a0', 'L': '#ffb070', 'M': '#ffb080', 'N': '#d08060', 'O': '#f09070', 'P': '#f0b080', 'Q': '#ffd090', 'R': '#d0a060', 'S': '#c09060', 'T': '#ff9090', 'U': '#f0a080', 'V': '#ffe0b0', 'W': '#f0c090', 'X': '#f0a070', 'Y': '#e0c0a0', 'Z': '#c0a080', 'a': '#f0a060', 'b': '#f0c080', 'c': '#e0b090', 'd': '#100000', 'e': '#f0d0a0', 'f': '#101000', 'g': '#000000', 'h': '#d0b090', 'i': '#e09060', 'j': '#f0d0b0', 'k': '#d0a070', 'l': '#c09050', 'm': '#e09050', 'n': '#e0a070', 'o': '#c08040', 'p': '#d09050', 'q': '#b08060'}, ('     ABBCD  ', '   DEFGFHI  ', '  JKFLFFMN  ', ' BHOPFQKQR  ', ' STUFFKVKWB ', ' BXPGWKVYZB ', ' Baabcdedf  ', ' BEEbdgJhD  ', '  BiPcDjk   ', '  lmmkJnaB  ', '  omGWWnp   ', '   qqJCBf   ')),
}

CAT_POSE_MINI: Dict[str, SpriteEntry] = {
    'up_left': ({'A': '#201010', 'B': '#d0a070', 'C': '#e0a080', 'D': '#ffc090', 'E': '#e0b070', 'F': '#e0a070', 'G': '#e09070', 'H': '#100000', 'I': '#f0d0a0', 'J': '#e0c090', 'K': '#ffb080', 'L': '#ffa090', 'M': '#c0a080', 'N': '#c0b090', 'O': '#101000', 'P': '#ffc080', 'Q': '#e09060', 'R': '#d0a080', 'S': '#f0d0b0', 'T': '#e0c0a0', 'U': '#f0c0a0', 'V': '#f0b080', 'W': '#d09060', 'X': '#c09060', 'Y': '#e0b090', 'Z': '#e09050', 'a': '#e0b080', 'b': '#f0c080', 'c': '#f0a060', 'd': '#201000'}, ('  AB    ', '  CDEFG ', ' AHIJKL ', ' MNOOPQ ', ' RSTUVW ', '  XYFZX ', '  aSbcZ ', '  RRBWd ')),
    'up': ({'A': '#d09070', 'B': '#d0a070', 'C': '#201000', 'D': '#e0a070', 'E': '#ffa090', 'F': '#ffc080', 'G': '#ffd0a0', 'H': '#ffc090', 'I': '#e0b070', 'J': '#100000', 'K': '#101000', 'L': '#c0a080', 'M': '#f0b080', 'N': '#c0a090', 'O': '#f0d0b0', 'P': '#e0d0b0', 'Q': '#d0b090', 'R': '#f0c090', 'S': '#e0a060', 'T': '#f0b090', 'U': '#f0c0a0', 'V': '#d09050', 'W': '#e0b080', 'X': '#e0b090', 'Y': '#201010', 'Z': '#f0a060', 'a': '#f0d0a0', 'b': '#f0b070', 'c': '#c08050', 'd': '#d0b080'}, (' ABCCBD ', ' EFGGHE ', ' IJKLJM ', ' MNOPQR ', ' STUURD ', '  VWXVY ', '  ZUabV ', '  cdXc  ')),
    'up_right': ({'A': '#e0a070', 'B': '#e0a080', 'C': '#e0b070', 'D': '#ffc090', 'E': '#d0a070', 'F': '#ffa090', 'G': '#ffb080', 'H': '#e0c090', 'I': '#f0d0a0', 'J': '#101000', 'K': '#e09060', 'L': '#f0c080', 'M': '#c0b090', 'N': '#c0a090', 'O': '#d09060', 'P': '#f0b070', 'Q': '#f0c0a0', 'R': '#e0c0a0', 'S': '#f0d0b0', 'T': '#c0a070', 'U': '#d09050', 'V': '#e0b090', 'W': '#c09060', 'X': '#f0a060', 'Y': '#201000', 'Z': '#e0b080', 'a': '#d0a080', 'b': '#c0a080'}, ('    A   ', ' BACDE  ', ' FGHIJ  ', ' KLJJMN ', ' OPQRST ', '  UAVW  ', ' WXLSC  ', ' YOZab  ')),
    'left': ({'A': '#201000', 'B': '#d0a070', 'C': '#e0b070', 'D': '#ffa090', 'E': '#f0b080', 'F': '#d0b090', 'G': '#f0c090', 'H': '#ffc080', 'I': '#f0a070', 'J': '#e0a060', 'K': '#101000', 'L': '#f0c080', 'M': '#f0b070', 'N': '#f0a060', 'O': '#d0c0a0', 'P': '#f0b0a0', 'Q': '#e09050', 'R': '#d0a080', 'S': '#e0b080', 'T': '#c08040', 'U': '#f0d0a0', 'V': '#f0b060', 'W': '#d08040', 'X': '#c0a070', 'Y': '#e0b090', 'Z': '#b08050', 'a': '#d0a060'}, ('  ABA   ', '  CDEA  ', ' FGHIJ  ', ' KKLMNA ', ' OPGMQA ', '  RSQTNA', '  SUMVW ', '  XYZa  ')),
    'center': ({'A': '#d09070', 'B': '#d0a070', 'C': '#201000', 'D': '#ffa090', 'E': '#ffb080', 'F': '#ffd090', 'G': '#e0a070', 'H': '#e0c090', 'I': '#f0d0b0', 'J': '#e0b070', 'K': '#101000', 'L': '#100000', 'M': '#f0b080', 'N': '#d0b090', 'O': '#e0c0a0', 'P': '#d09060', 'Q': '#e0b090', 'R': '#201010', 'S': '#e0a060', 'T': '#f0c0a0', 'U': '#f0d0a0', 'V': '#f0a070', 'W': '#d09050', 'X': '#b08050', 'Y': '#e0b080', 'Z': '#c08050'}, (' ABCCBA ', ' DEFFED ', ' GHIIHG ', ' JKLLKM ', ' BNOONG ', '  PQQPR ', '  STUVW ', '  XYQZ  ')),
    'right': ({'A': '#201000', 'B': '#d09070', 'C': '#c09050', 'D': '#f0b080', 'E': '#ffa090', 'F': '#e0b070', 'G': '#e0a060', 'H': '#ffc080', 'I': '#f0c090', 'J': '#e0c090', 'K': '#f0a060', 'L': '#f0b070', 'M': '#100000', 'N': '#101000', 'O': '#e0b090', 'P': '#d0c0a0', 'Q': '#b07040', 'R': '#e09050', 'S': '#e0b080', 'T': '#d0a080', 'U': '#d08040', 'V': '#f0a070', 'W': '#f0d0a0', 'X': '#d09060', 'Y': '#c08050', 'Z': '#d0a070'}, ('   AB   ', '  CDEF  ', '  GDHIJ ', ' AKLIMN ', ' AGLIOP ', 'AGQRST  ', ' UKVWS  ', '  XYSZ  ')),
    'down_left': ({'A': '#201000', 'B': '#e0a080', 'C': '#d0a060', 'D': '#c09060', 'E': '#c08060', 'F': '#f0a080', 'G': '#ffc070', 'H': '#ffb070', 'I': '#f0c080', 'J': '#c0a070', 'K': '#ffd090', 'L': '#ffc080', 'M': '#f0d0a0', 'N': '#ffd0a0', 'O': '#f0c090', 'P': '#f0b080', 'Q': '#e09070', 'R': '#d0a080', 'S': '#100000', 'T': '#f0b070', 'U': '#e09050', 'V': '#d0b080', 'W': '#101000', 'X': '#e0a070', 'Y': '#e0a060', 'Z': '#e0b080', 'a': '#e0a050', 'b': '#c09050', 'c': '#c08050'}, (' ABCD   ', ' EFGHIA ', ' JKKLFF ', ' JMNOPQ ', ' ARSSTU ', '  VWRXA ', '  YZZab ', '  cRRE  ')),
    'down': ({'A': '#c0a060', 'B': '#d0a060', 'C': '#c09060', 'D': '#201000', 'E': '#f0a080', 'F': '#f0c080', 'G': '#ffc070', 'H': '#f09080', 'I': '#ffc090', 'J': '#ffd090', 'K': '#f0b070', 'L': '#ffd0a0', 'M': '#f0c090', 'N': '#100000', 'O': '#e0b090', 'P': '#e0b070', 'Q': '#201010', 'R': '#101000', 'S': '#d0a080', 'T': '#e09050', 'U': '#e0a060', 'V': '#c08050', 'W': '#d0b080', 'X': '#c08060'}, ('  ABBC  ', 'DEFGGFED', 'DHFIJFHD', ' KFLLMK ', ' KNOONP ', ' QRSSRQ ', ' DTOOUD ', '  VSWX  ')),
    'down_right': ({'A': '#c09060', 'B': '#c0a060', 'C': '#e0a080', 'D': '#201010', 'E': '#f0c080', 'F': '#ffc070', 'G': '#ffc080', 'H': '#f0a080', 'I': '#d08060', 'J': '#ffd0a0', 'K': '#d0a070', 'L': '#e09070', 'M': '#f0b080', 'N': '#f0c090', 'O': '#ffd0b0', 'P': '#f0d0a0', 'Q': '#c0a070', 'R': '#d09050', 'S': '#f0b070', 'T': '#d0a080', 'U': '#000000', 'V': '#d0b080', 'W': '#101000', 'X': '#201000', 'Y': '#e0a060', 'Z': '#e0b090', 'a': '#c09050', 'b': '#e09050', 'c': '#c08050', 'd': '#e0b080', 'e': '#b08050'}, ('   ABCD ', ' DEFGHI ', ' HHGJJK ', ' LMNOPQ ', ' RSTUVW ', ' XYTWZD ', ' abCZY  ', '  cdTe  ')),
}


# ── Hand-polished crisp faces matching the official 3×3 sticker sheet ─────────
def _paint_pixels(entry: SpriteEntry, updates: list[tuple[int, int, str]]) -> SpriteEntry:
    pal, rows = entry
    new_pal = dict(pal)
    grid = [list(r) for r in rows]
    inv = {v.lower(): k for k, v in new_pal.items()}
    pool = [ch for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%^&*()-+=[]{}|;:,.<>?/~" if ch not in new_pal]
    for x, y, hx in updates:
        if not (0 <= y < len(grid) and 0 <= x < len(grid[y])):
            continue
        hl = hx.lower()
        if hl in inv:
            k = inv[hl]
        else:
            k = pool.pop(0)
            new_pal[k] = hl
            inv[hl] = k
        grid[y][x] = k
    return new_pal, tuple("".join(r) for r in grid)


# Crisp smiling ^ ^ eyes, rosy blush, tiny nose & gentle smile on happy
CAT_SHEET_HERO['happy'] = _paint_pixels(CAT_SHEET_HERO['happy'], [
    # Left smiling ^ eye
    (3, 4, '#1a0d06'), (2, 5, '#1a0d06'), (4, 5, '#1a0d06'),
    # Right smiling ^ eye
    (8, 4, '#1a0d06'), (7, 5, '#1a0d06'), (9, 5, '#1a0d06'),
    # Soft rosy cheeks
    (2, 6, '#ff8aa3'), (9, 6, '#ff8aa3'),
    # Cute espresso nose & gentle smile
    (5, 6, '#221008'), (6, 6, '#221008'),
    (4, 7, '#a85a3a'), (5, 7, '#f2d4b8'), (6, 7, '#f2d4b8'), (7, 7, '#a85a3a'),
])
CAT_SHEET_MINI['happy'] = _paint_pixels(CAT_SHEET_MINI['happy'], [
    (2, 3, '#1a0d06'), (5, 3, '#1a0d06'),
    (1, 4, '#ff8aa3'), (6, 4, '#ff8aa3'),
    # Centered symmetric cute smile (fixes single dark pixel shifted under left eye)
    (3, 4, '#7a3426'), (4, 4, '#7a3426'),
])

# Bold golden sparkling star-eyes + joyful open coral-pink mouth on stars
CAT_SHEET_HERO['stars'] = _paint_pixels(CAT_SHEET_HERO['stars'], [
    # Dark outer socket backing + bright golden 4-pt star left eye
    (2, 4, '#1a0d06'), (3, 4, '#ffe600'), (4, 4, '#1a0d06'),
    (2, 5, '#ffbe0b'), (3, 5, '#fff9b0'), (4, 5, '#ffbe0b'),
    # Dark outer socket backing + bright golden 4-pt star right eye
    (7, 4, '#1a0d06'), (8, 4, '#ffe600'), (9, 4, '#1a0d06'),
    (7, 5, '#ffbe0b'), (8, 5, '#fff9b0'), (9, 5, '#ffbe0b'),
    # Rosy blush + tiny nose
    (2, 6, '#ff8aa3'), (9, 6, '#ff8aa3'),
    (5, 5, '#221008'), (6, 5, '#221008'),
    # Joyful open coral-pink laughing mouth
    (4, 6, '#1a0d06'), (5, 6, '#f43f5e'), (6, 6, '#fb7185'), (7, 6, '#1a0d06'),
    (5, 7, '#e11d48'), (6, 7, '#fb7185'),
])
CAT_SHEET_MINI['stars'] = _paint_pixels(CAT_SHEET_MINI['stars'], [
    (1, 3, '#1a0d06'), (2, 3, '#ffe600'),
    (5, 3, '#ffe600'), (6, 3, '#1a0d06'),
    (3, 4, '#f43f5e'), (4, 4, '#fb7185'),
])

# Cute animated thinking expressions (floating dot -> cloud bubbles -> glowing bulb!)
CAT_SHEET_HERO['thinking_1'] = _paint_pixels(CAT_POSE_HERO['up_left'], [
    (10, 1, '#93c5fd'), (11, 1, '#e0f2fe'),
    (4, 6, '#f43f5e'),
])
CAT_SHEET_HERO['thinking_2'] = _paint_pixels(CAT_POSE_HERO['up'], [
    (8, 1, '#93c5fd'),
    (9, 0, '#e0f2fe'), (10, 0, '#ffffff'), (11, 0, '#bae6fd'),
    (5, 6, '#221008'), (6, 6, '#f43f5e'),
])
CAT_SHEET_HERO['thinking_bulb'] = _paint_pixels(CAT_POSE_HERO['up_right'], [
    # Cute mini glowing idea lightbulb above ear
    (9, 0, '#fffbeb'), (10, 0, '#fde047'), (11, 0, '#fffbeb'),
    (10, 1, '#facc15'), (10, 2, '#94a3b8'),
    # Bright curious gleam
    (3, 5, '#ffffff'), (8, 5, '#ffffff'),
])

CAT_SHEET_MINI['thinking_1'] = _paint_pixels(CAT_POSE_MINI['up_left'], [(7, 0, '#93c5fd')])
CAT_SHEET_MINI['thinking_2'] = _paint_pixels(CAT_POSE_MINI['up'], [(6, 0, '#e0f2fe'), (7, 0, '#ffffff')])
CAT_SHEET_MINI['thinking_bulb'] = _paint_pixels(CAT_POSE_MINI['up_right'], [(6, 0, '#fde047'), (7, 0, '#fffbeb')])


# ── Agent-Color Mascot Variants + Customizable Kitty Skin Tones ──────────────

KITTY_SKIN_TONES: Dict[str, Tuple[str, str]] = {
    "peach":    ("Peach Apricot",   "#f5a962"),
    "honey":    ("Golden Honey",    "#facc15"),
    "vanilla":  ("Cream Vanilla",   "#fde68a"),
    "sakura":   ("Sakura Pink",     "#f472b6"),
    "sky":      ("Sky Blue",        "#38bdf8"),
    "mint":     ("Mint Sage",       "#34d399"),
    "lavender": ("Scholar Violet",  "#a78bfa"),
    "indigo":   ("Twilight Indigo", "#818cf8"),
    "ruby":     ("Ruby Coral",      "#f87171"),
    "teal":     ("Cyber Teal",      "#2dd4bf"),
    "mocha":    ("Mocha Cocoa",     "#c08457"),
    "snow":     ("Snow Pearl",      "#e2e8f0"),
}

AGENT_MASCOT_VARIANTS: Dict[str, Dict[str, Any]] = {
    "nova":     {"name": "Nova Operator",   "tint": (187, 154, 247), "blend": 0.58, "accessory": "crown",       "acc_hi": "#fde047", "acc_lo": "#7c3aed", "acc_mid": "#c084fc"},
    "agent":    {"name": "Nova Operator",   "tint": (187, 154, 247), "blend": 0.58, "accessory": "crown",       "acc_hi": "#fde047", "acc_lo": "#7c3aed", "acc_mid": "#c084fc"},
    "alex":     {"name": "Alex Saffron",    "tint": (250, 204, 21),  "tint_end": (255, 140, 0), "blend": 0.72, "accessory": "hardhat", "acc_hi": "#fde047", "acc_lo": "#c2410c", "acc_mid": "#fb923c"},
    "build":    {"name": "Alex Saffron",    "tint": (250, 204, 21),  "tint_end": (255, 140, 0), "blend": 0.72, "accessory": "hardhat", "acc_hi": "#fde047", "acc_lo": "#c2410c", "acc_mid": "#fb923c"},
    "research": {"name": "Scholar Violet",  "tint": (255, 105, 180), "blend": 0.60, "accessory": "mortarboard", "acc_hi": "#fde047", "acc_lo": "#1e1b4b", "acc_mid": "#4f46e5"},
    "plan":     {"name": "Scout Emerald",   "tint": (52, 211, 153),  "blend": 0.60, "accessory": "beret",       "acc_hi": "#10b981", "acc_lo": "#064e3b", "acc_mid": "#059669"},
    "debugger": {"name": "Alex Saffron",    "tint": (250, 204, 21),  "tint_end": (255, 140, 0), "blend": 0.72, "accessory": "hardhat", "acc_hi": "#fde047", "acc_lo": "#c2410c", "acc_mid": "#fb923c"},
    "notebook": {"name": "Caramel Scholar", "tint": (122, 162, 247), "blend": 0.56, "accessory": "bowtie",      "acc_hi": "#818cf8", "acc_lo": "#312e81", "acc_mid": "#6366f1"},
    "vision":   {"name": "Sakura Vision",   "tint": (244, 114, 182), "blend": 0.60, "accessory": "goggles",     "acc_hi": "#22d3ee", "acc_lo": "#0e7490", "acc_mid": "#ecfeff"},
    "multi_ai": {"name": "Astral Multi-AI", "tint": (250, 204, 21),  "blend": 0.45, "accessory": "halo",        "acc_hi": "#fef08a", "acc_lo": "#f59e0b", "acc_mid": "#fde047"},
}


def _hex_to_rgb_safe(hx: str) -> Tuple[int, int, int] | None:
    s = str(hx or "").strip().lstrip("#")
    if len(s) != 6:
        return None
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return None


_SKIN_CACHE: Dict[str, Any] = {"ts": 0.0, "tones": {}, "accents": {}}
_VARIANT_CACHE: Dict[Tuple[Any, ...], SpriteEntry] = {}


def invalidate_sprite_cache() -> None:
    _SKIN_CACHE["ts"] = 0.0
    _VARIANT_CACHE.clear()


def resolve_kitty_skin_hex(mode_key: str = "agent") -> str | None:
    """Return user-chosen skin tone hex for ``mode_key`` if configured.
    Cached for 1.0s (invalidated instantly on skin-tone edits) to avoid
    per-frame disk reads that previously caused 1 FPS animation stutter!"""
    import time as _t
    mk = str(mode_key or "nova").strip().lower()
    now = _t.monotonic()
    if now - _SKIN_CACHE["ts"] > 1.0:
        tones_map: Dict[str, str] = {}
        acc_map: Dict[str, str] = {}
        try:
            from .. import config as _cfg
            cfg = _cfg.load_config()
            raw_t = getattr(cfg, "kitty_skin_tones", None) or {}
            if isinstance(raw_t, dict):
                tones_map = {str(k).lower(): str(v) for k, v in raw_t.items() if _hex_to_rgb_safe(v)}
        except Exception:
            pass
        try:
            from .. import ai_modes
            for k in getattr(ai_modes, "MODE_META", {}):
                cur = ai_modes.accent_hex(k)
                if cur and k in getattr(ai_modes, "_DEFAULT_MODE_META", {}):
                    def_rgb = ai_modes._DEFAULT_MODE_META[k]["accent"]
                    def_hex = f"#{def_rgb[0]:02x}{def_rgb[1]:02x}{def_rgb[2]:02x}"
                    if cur.lower() != def_hex.lower():
                        acc_map[k.lower()] = cur
        except Exception:
            pass
        _SKIN_CACHE["ts"] = now
        _SKIN_CACHE["tones"] = tones_map
        _SKIN_CACHE["accents"] = acc_map
    return _SKIN_CACHE["tones"].get(mk) or _SKIN_CACHE["accents"].get(mk)


def _recolor_hex_for_fur(hx: str, tint_rgb: Tuple[int, int, int], blend: float) -> str:
    if blend <= 0.0 or not hx or not hx.startswith("#") or len(hx) != 7:
        return hx
    r, g, b = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    # Preserve dark outlines/eyes (<78), pure white sparkles (>235), and vivid reds/yellows/blues/pinks!
    if lum < 78 or (r > 235 and g > 235 and b > 235):
        return hx
    if r > 200 and g < 115 and b < 135:  # heart red / open mouth / coral tongue
        return hx
    if r > 200 and g > 175 and b < 90:  # star/sparkle/bulb gold
        return hx
    if b > 140 and r < 155:  # sleepy Zzz & thought bubbles
        return hx
    if r > 200 and g < 170 and b > 140:  # coral-pink inner ear / rosy blush
        return hx
    # Warm peach-apricot fur pixels (R >= G >= B)
    if r >= g and r > b + 20:
        scale = max(0.35, min(1.25, lum / 178.0))
        tr = min(255, int(tint_rgb[0] * scale))
        tg = min(255, int(tint_rgb[1] * scale))
        tb = min(255, int(tint_rgb[2] * scale))
        nr = int(r * (1.0 - blend) + tr * blend)
        ng = int(g * (1.0 - blend) + tg * blend)
        nb = int(b * (1.0 - blend) + tb * blend)
        return f"#{max(0, min(255, nr)):02x}{max(0, min(255, ng)):02x}{max(0, min(255, nb)):02x}"
    return hx


def variant_sprite(entry: SpriteEntry, mode_key: str = "nova", skin_hex: str | None = None) -> SpriteEntry:
    """Return a cached recolored copy of ``entry`` matching kitty skin tone + accessory."""
    base_pal, base_rows = entry
    mk = str(mode_key or "nova").strip().lower()
    eff_hex = skin_hex or resolve_kitty_skin_hex(mk)
    ck = (id(base_rows), mk, (eff_hex or "").lower())
    cached = _VARIANT_CACHE.get(ck)
    if cached is not None:
        return cached
    cfg = AGENT_MASCOT_VARIANTS.get(mk, AGENT_MASCOT_VARIANTS["nova"])
    custom_rgb = _hex_to_rgb_safe(eff_hex) if eff_hex else None
    tint_rgb = custom_rgb if custom_rgb is not None else cfg["tint"]
    tint_end = cfg.get("tint_end") if custom_rgb is None else None
    blend = 0.68 if custom_rgb is not None else cfg["blend"]
    pal = {k: _recolor_hex_for_fur(v, tint_rgb, blend) for k, v in base_pal.items()}
    # Apply rich vertical gradient skin tone (e.g. Alex: bright Yellow crown -> deep Saffron paws!)
    _key_chars = (
        "!@#$%^&*()-+=[]{}|;:,.<>?/~0123456789"
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        + "".join(chr(c) for c in range(0x00C0, 0x0180))
    )
    if tint_end is not None and len(base_rows) >= 2:
        h_g = len(base_rows)
        row_pool = [ch for ch in _key_chars if ch not in pal]
        grad_grid = [list(r) for r in base_rows]
        grad_cache: dict[tuple[str, int], str] = {}
        for ry in range(h_g):
            band = min(2, (ry * 3) // max(1, h_g))
            t = band / 2.0
            row_tint = (
                int(tint_rgb[0] + (tint_end[0] - tint_rgb[0]) * t),
                int(tint_rgb[1] + (tint_end[1] - tint_rgb[1]) * t),
                int(tint_rgb[2] + (tint_end[2] - tint_rgb[2]) * t),
            )
            for rx, ch in enumerate(grad_grid[ry]):
                if ch not in base_pal:
                    continue
                new_hx = _recolor_hex_for_fur(base_pal[ch], row_tint, blend)
                if new_hx != pal.get(ch):
                    g_ck = (ch, band)
                    if g_ck not in grad_cache:
                        if len(row_pool) > 4:
                            nk = row_pool.pop(0)
                            pal[nk] = new_hx
                            grad_cache[g_ck] = nk
                        else:
                            grad_cache[g_ck] = ch
                    grad_grid[ry][rx] = grad_cache[g_ck]
        base_rows = tuple("".join(r) for r in grad_grid)
    acc = cfg["accessory"]
    _pool = [ch for ch in _key_chars if ch not in pal]
    hi_k, lo_k, mid_k = _pool[0], _pool[1], _pool[2]
    pal[hi_k] = cfg["acc_hi"]
    pal[lo_k] = cfg["acc_lo"]
    pal[mid_k] = cfg.get("acc_mid", cfg["acc_hi"])
    grid = [list(r) for r in base_rows]
    h = len(grid)
    w = len(grid[0]) if h else 0
    if w >= 8 and h >= 8:
        cx = w // 2
        if acc == "crown":
            grid[0][max(0, cx - 2)] = hi_k
            grid[0][cx] = hi_k
            grid[0][min(w - 1, cx + 2)] = hi_k
            for dx in range(-2, 3):
                if 0 <= cx + dx < w:
                    grid[1][cx + dx] = lo_k if abs(dx) == 1 else hi_k
        elif acc == "hardhat":
            for dx in range(-2, 3):
                if 0 <= cx + dx < w:
                    grid[0][cx + dx] = hi_k
            for dx in range(-3, 4):
                if 0 <= cx + dx < w:
                    grid[1][cx + dx] = lo_k
        elif acc == "beret":
            for dx in range(-2, 2):
                if 0 <= cx + dx < w:
                    grid[0][cx + dx] = hi_k
            for dx in range(-2, 3):
                if 0 <= cx + dx < w:
                    grid[1][cx + dx] = lo_k
        elif acc == "cap":
            for dx in range(-2, 3):
                if 0 <= cx + dx < w:
                    grid[0][cx + dx] = hi_k
            for dx in range(-1, 4):
                if 0 <= cx + dx < w:
                    grid[1][cx + dx] = lo_k
        elif acc == "halo":
            for dx in range(-2, 3):
                if 0 <= cx + dx < w:
                    grid[0][cx + dx] = hi_k if abs(dx) != 2 else lo_k
        elif acc == "mortarboard":
            # Scholar cap perched cleanly on top rows (keeps both eyes 100% open!)
            if h >= 10:
                for dx in range(-3, 3):
                    if 0 <= cx + dx < w:
                        grid[0][cx + dx] = mid_k
                grid[0][max(0, cx - 1)] = hi_k  # gold top pin
                for dx in range(-2, 2):
                    if 0 <= cx + dx < w:
                        grid[1][cx + dx] = lo_k
                # Gold hanging tassel on the right edge beside ear
                if cx + 3 < w:
                    grid[1][cx + 3] = hi_k
                    grid[2][cx + 3] = hi_k
                elif cx + 2 < w:
                    grid[1][cx + 2] = hi_k
            else:
                for dx in range(-3, 3):
                    if 0 <= cx + dx < w:
                        grid[0][cx + dx] = mid_k
                grid[0][max(0, cx - 1)] = hi_k
                for dx in range(-2, 2):
                    if 0 <= cx + dx < w:
                        grid[1][cx + dx] = lo_k
                if cx + 2 < w:
                    grid[1][cx + 2] = hi_k
        elif acc == "goggles":
            # Futuristic cyan vision goggles perched on the forehead ABOVE the eyes!
            if h >= 10:
                for dx in range(-4, 4):
                    px = cx + dx
                    if 0 <= px < w:
                        grid[1][px] = hi_k if dx in (-3, -2, 1, 2) else lo_k
                        grid[2][px] = (
                            mid_k if dx in (-3, 1)
                            else (hi_k if dx in (-2, 2) else lo_k)
                        )
            else:
                for dx in range(-3, 3):
                    px = cx + dx
                    if 0 <= px < w:
                        grid[0][px] = hi_k if dx in (-2, 1) else lo_k
                        grid[1][px] = (
                            mid_k if dx == -2
                            else (hi_k if dx in (-1, 1) else lo_k)
                        )
        elif acc == "bowtie":
            by = min(h - 3, h - 4)
            for dx, k_c in ((-1, hi_k), (0, lo_k), (1, hi_k)):
                if 0 <= cx + dx < w:
                    grid[by][cx + dx] = k_c
    res = (pal, tuple("".join(row) for row in grid))
    if len(_VARIANT_CACHE) > 256:
        _VARIANT_CACHE.clear()
    _VARIANT_CACHE[ck] = res
    return res


def sprite_to_rich_text(entry: SpriteEntry, side_lines: list[tuple[str, str]] | None = None):
    """Render any SpriteEntry into crisp true-color half-blocks (transparent bg)."""
    from rich.text import Text

    pal, rows = entry
    text = Text(no_wrap=True, end="")
    n_rows = len(rows) // 2
    side = side_lines or []
    for ry in range(n_rows):
        top_s = rows[ry * 2]
        bot_s = rows[ry * 2 + 1]
        for x in range(len(top_s)):
            ct = pal.get(top_s[x])
            cb = pal.get(bot_s[x])
            if ct and cb:
                if ct == cb:
                    text.append("█", style=ct)
                else:
                    text.append("▀", style=f"{ct} on {cb}")
            elif ct:
                text.append("▀", style=ct)
            elif cb:
                text.append("▄", style=cb)
            else:
                text.append(" ")
        if ry < len(side) and side[ry][0]:
            text.append("  " + side[ry][0], style=side[ry][1])
        if ry < n_rows - 1:
            text.append("\n")
    return text
