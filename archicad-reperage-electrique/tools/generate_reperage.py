"""
Repérage électrique -> DXF pour ArchiCAD.

Lit les positions des luminaires relevées sur les photos des plans annotés,
corrige la perspective des photos (homographie) pour obtenir des coordonnées
réelles en centimètres, puis génère un DXF par niveau avec :
  - un bloc par symbole de la légende (projecteur, spot, spot étanche, ...)
  - un calque par type de luminaire
  - la légende dessinée à côté du plan
  - un calque REF-CALAGE (contour / cotes de référence) pour caler le DXF
    sur le plan ArchiCAD.

Usage : python3 generate_reperage.py   (depuis ce dossier)
Dépendances : ezdxf, numpy, opencv-python-headless, pillow
"""
import os
import numpy as np
import cv2
import ezdxf
from ezdxf.enums import TextEntityAlignment

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DXF = os.path.join(HERE, "..", "dxf")
OUT_PNG = os.path.join(HERE, "..", "preview")

# --------------------------------------------------------------------------
# Légende (calque, couleur ACI, libellé)
# --------------------------------------------------------------------------
LEGEND = [
    ("projecteur", "E-PROJECTEUR", 1, "Projecteur"),
    ("spot", "E-SPOT", 5, "Spot"),
    ("etanche", "E-SPOT-ETANCHE", 4, "Spot étanche"),
    ("laser", "E-SPOT-LASER", 6, "Spot laser"),
    ("rail", "E-RAIL-MAGNETIQUE", 3, "Rail magnétique encastré"),
    ("susp", "E-SUSPENSION", 30, "Suspension"),
    ("panel", "E-PANEL", 140, "Panel"),
    ("applique", "E-APPLIQUE", 32, "Applique"),
]
LAYER = {k: l for k, l, c, t in LEGEND}

# --------------------------------------------------------------------------
# Calage photo -> centimètres
# --------------------------------------------------------------------------
def homography_rect(px_corners, width, height):
    """px_corners = TL, TR, BR, BL (pixels) -> rectangle width x height (cm), Y vers le bas."""
    src = np.float32(px_corners)
    dst = np.float32([[0, 0], [width, 0], [width, height], [0, height]])
    return cv2.getPerspectiveTransform(src, dst)


def apply(H, pts):
    pts = np.asarray(pts, dtype=np.float64).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(pts, H).reshape(-1, 2)


def solve_height(px_corners, width, ref_rect_px, ref_w, ref_h):
    """Cherche la hauteur réelle du cadre pour que la pièce de référence
    (rectangle intérieur connu) ait ses vraies proportions."""
    best = None
    for h in np.arange(width * 0.6, width * 1.6, 1.0):
        H = homography_rect(px_corners, width, h)
        p = apply(H, ref_rect_px)
        w = (np.linalg.norm(p[1] - p[0]) + np.linalg.norm(p[2] - p[3])) / 2
        hh = (np.linalg.norm(p[3] - p[0]) + np.linalg.norm(p[2] - p[1])) / 2
        err = abs(w / hh - ref_w / ref_h)
        if best is None or err < best[0]:
            best = (err, h)
    return best[1]


def homography_from_dims(xticks, yticks, y_of_xline, x_of_yline):
    """Homographie à partir de deux chaînes de cotes :
    xticks : [(u, v, X)] points d'une cote horizontale (Y réel = y_of_xline)
    yticks : [(u, v, Y)] points d'une cote verticale (X réel = x_of_yline)"""
    A, b = [], []
    for u, v, X in xticks:
        A.append([u, v, 1, 0, 0, 0, -X * u, -X * v]); b.append(X)
        Y = y_of_xline
        A.append([0, 0, 0, u, v, 1, -Y * u, -Y * v]); b.append(Y)
    for u, v, Y in yticks:
        X = x_of_yline
        A.append([u, v, 1, 0, 0, 0, -X * u, -X * v]); b.append(X)
        A.append([0, 0, 0, u, v, 1, -Y * u, -Y * v]); b.append(Y)
    h, *_ = np.linalg.lstsq(np.array(A, float), np.array(b, float), rcond=None)
    return np.append(h, 1).reshape(3, 3)


# --------------------------------------------------------------------------
# Relevé des symboles (coordonnées pixels sur les photos)
#   ("type", (u, v))                      symbole ponctuel
#   ("susp", (u, v), rayon_cm)            suspension (taille dessinée)
#   ("panel", (u1, v1, u2, v2))           panel rectangulaire (coins)
#   ("laser", (u1, v1, u2, v2), n_spots)  spot laser (boîtier)
#   ("rail", [(u, v), ...])               rail magnétique (polyligne)
#   ("note", [(u, v), ...], "texte")      annotation manuscrite
# --------------------------------------------------------------------------
RDC = dict(
    name="RDC",
    title="REZ-DE-CHAUSSEE - REPERAGE ELECTRIQUE",
    photo="photo_rdc.jpg",
    rotate180=False,
    frame=[(352, 347), (1317, 298), (1367, 1347), (308, 1363)],
    frame_w=2389,
    ref_rect=[(348, 539), (546, 537), (546, 719), (348, 719)],  # cuisine technique
    ref_wh=(470, 492),
    elevator=[(607, 600), (682, 600), (682, 672), (607, 672)],
    items=[
        # Cuisine technique
        ("projecteur", (389, 588)), ("projecteur", (478, 586)),
        ("projecteur", (398, 688)), ("projecteur", (505, 684)),
        # Escalier / ascenseur
        ("applique", (556, 600)), ("applique", (556, 664)),
        ("applique", (726, 598)), ("applique", (726, 650)),
        ("projecteur", (637, 690)), ("projecteur", (665, 690)),
        # Hall / dégagement
        ("spot", (572, 725)), ("spot", (588, 725)),
        ("spot", (706, 728)), ("spot", (722, 728)),
        ("spot", (523, 789)), ("spot", (523, 802)),
        ("spot", (575, 823)), ("spot", (578, 837)),
        ("spot", (721, 819)), ("spot", (725, 830)),
        ("spot", (577, 953)), ("spot", (588, 953)),
        ("spot", (711, 953)), ("spot", (722, 953)),
        # SDB invités / WC
        ("susp", (444, 752), 18),
        ("spot", (361, 792)),
        ("spot", (436, 791)), ("spot", (448, 791)),
        # Jardinière
        ("susp", (653, 814), 45),
        # Séjour
        ("spot", (360, 884)), ("spot", (372, 884)),
        ("spot", (521, 882)), ("spot", (530, 884)),
        ("laser", (405, 953, 469, 973), 3),
        ("spot", (348, 1050)), ("spot", (357, 1050)),
        ("spot", (512, 1049)),
        # Entrée (vide double hauteur)
        ("susp", (632, 1052), 45),
        ("note", [(553, 996), (744, 987)], ""),
        ("note", [(553, 996), (744, 1100)], ""),
        ("note", [(744, 987), (553, 1100)], ""),
        # Cuisine américaine / îlot
        ("panel", (788, 569, 796, 606)), ("panel", (797, 650, 805, 688)),
        # Salle à manger
        ("spot", (847, 567)), ("spot", (857, 567)),
        ("spot", (955, 554)), ("spot", (964, 555)),
        ("spot", (862, 686)), ("spot", (875, 686)),
        ("spot", (967, 681)), ("spot", (980, 681)),
        ("susp", (903, 620), 40),
        # Double salon réception / séjour
        ("rail", [(844, 745), (775, 745), (775, 882)]),
        ("rail", [(800, 866), (803, 932), (962, 929)]),
        ("susp", (912, 837), 50),
        ("spot", (787, 959)), ("spot", (803, 956)),
        ("spot", (985, 960)), ("spot", (998, 960)),
        ("spot", (784, 1028)), ("spot", (785, 1040)),
        ("spot", (994, 1016)), ("spot", (1000, 1027)),
        ("laser", (862, 1025, 925, 1044), 4),
        ("spot", (789, 1100)), ("spot", (800, 1098)),
        ("spot", (985, 1097)), ("spot", (994, 1096)),
    ],
)

SOUS_SOL = dict(
    name="SOUS-SOL",
    title="SOUS-SOL (-2,80) - REPERAGE ELECTRIQUE",
    photo="photo_sous_sol.jpg",
    rotate180=False,
    frame=[(73, 268), (1471, 236), (1498, 1759), (27, 1797)],
    frame_w=2389,
    ref_rect=[(725, 1112), (1025, 1112), (1025, 1412), (725, 1412)],  # dressing
    ref_wh=(480, 502),
    elevator=[(443, 651), (544, 651), (544, 752), (443, 752)],
    building=[(65, 450), (1027, 450), (1043, 1447), (37, 1447)],  # enveloppe bloc principal
    items=[
        # SDB chambre d'invité
        ("etanche", (87, 499)), ("etanche", (143, 502)), ("etanche", (190, 502)),
        # Cour anglaise
        ("panel", (240, 474, 298, 524)),
        ("applique", (359, 477)), ("applique", (482, 477)),
        ("applique", (592, 477)), ("applique", (806, 477)),
        # Chambre d'invité
        ("spot", (106, 591)), ("spot", (104, 605)),
        ("spot", (312, 591)), ("spot", (314, 607)),
        ("spot", (223, 668)), ("spot", (228, 683)),
        ("spot", (91, 751)), ("spot", (90, 772)),
        ("spot", (311, 757)), ("spot", (307, 779)),
        ("note", [(62, 674), (223, 674)], "2m"),
        # Escalier
        ("applique", (365, 599)), ("applique", (362, 688)),
        # Réserve alimentaire
        ("panel", (473, 591, 515, 627)), ("panel", (564, 597, 592, 627)),
        # Dégagement / open space
        ("spot", (384, 777)), ("spot", (407, 777)),
        ("spot", (535, 783)), ("spot", (555, 783)), ("spot", (578, 783)), ("spot", (598, 783)),
        ("spot", (661, 594)), ("spot", (681, 594)),
        ("spot", (936, 602)), ("spot", (956, 597)),
        ("spot", (665, 747)), ("spot", (667, 781)),
        ("laser", (783, 744, 803, 828), 4),
        ("rail", [(948, 722), (975, 957), (766, 957)]),
        ("spot", (479, 856)), ("spot", (501, 856)),
        ("spot", (572, 862)), ("spot", (591, 862)),
        ("spot", (581, 955)), ("spot", (597, 953)),
        ("spot", (667, 951)), ("spot", (687, 950)),
        # Parking / outillage : rails magnétiques
        ("rail", [(48, 867), (221, 868)]),
        ("rail", [(46, 933), (318, 934)]),
        ("rail", [(46, 996), (223, 996)]),
        ("rail", [(46, 1057), (340, 1068)]),
        ("rail", [(415, 1065), (523, 1065)]),
        ("rail", [(40, 1132), (176, 1136)]),
        ("rail", [(40, 1189), (301, 1197)]),
        ("rail", [(357, 1196), (521, 1196)]),
        # Chambre personnel femme / SDB réception
        ("spot", (612, 1066)), ("spot", (634, 1059)),
        ("spot", (775, 1036)), ("spot", (847, 1036)),
        # Salle de bain (personnel)
        ("etanche", (559, 1178)), ("etanche", (616, 1178)), ("etanche", (687, 1178)),
        # Dressing / débarras
        ("panel", (789, 1175, 829, 1213)), ("panel", (927, 1178, 967, 1216)),
        ("panel", (789, 1325, 829, 1363)), ("panel", (930, 1325, 970, 1363)),
        # Salle de bain / chambre bas
        ("etanche", (656, 1275)), ("etanche", (661, 1334)), ("etanche", (666, 1391)),
        ("susp", (515, 1350), 18),
    ],
)

# Étage : photo prise à l'envers -> tournée de 180°, coordonnées sur l'image tournée.
ETAGE = dict(
    name="ETAGE",
    title="ETAGE (+4,70) - REPERAGE ELECTRIQUE",
    photo="photo_etage.jpg",
    rotate180=True,
    # chaînes de cotes : haut (28 / 455 / 922) et droite (223 / 377 / 371 / 690)
    xticks=[(128, 320, 0), (152, 320, 28), (557, 318, 483), (1385, 313, 1405)],
    yticks=[(1466, 369, 0), (1441, 576, 223), (1408, 895, 600),
            (1374, 1180, 971), (1328, 1616, 1661)],
    y_of_xline=-55, x_of_yline=1505,
    elevator=[(291, 536), (450, 536), (450, 696), (291, 696)],
    items=[
        # Escalier / ascenseur
        ("applique", (181, 505)), ("applique", (197, 668)),
        ("applique", (559, 499)), ("applique", (562, 693)),
        ("projecteur", (362, 730)), ("projecteur", (406, 730)),
        # Suite junior (gauche)
        ("spot", (603, 421)), ("spot", (607, 436)),
        ("spot", (617, 730)), ("spot", (622, 746)),
        ("spot", (750, 592)), ("spot", (750, 608)),
        ("note", [(587, 602), (744, 592)], "2m"),
        ("spot", (875, 722)), ("spot", (875, 738)),
        # Salle de bain junior
        ("spot", (897, 421)), ("spot", (900, 442)),
        ("etanche", (969, 458)), ("etanche", (1084, 442)), ("etanche", (1187, 446)),
        ("etanche", (1066, 521)), ("etanche", (1194, 521)),
        ("etanche", (1300, 425)),
        ("applique", (1372, 500)),
        # Suite junior (droite)
        ("spot", (1016, 577)), ("spot", (1017, 605)), ("spot", (1044, 599)),
        ("note", [(1134, 571), (1128, 667)], "2m"),
        ("spot", (1122, 708)), ("spot", (1153, 708)),
        ("applique", (1153, 777)),
        ("spot", (1258, 600)), ("spot", (1296, 600)),
        ("spot", (1242, 842)), ("spot", (1279, 846)),
        ("spot", (1036, 841)),
        # Palier / cuisine américaine
        ("spot", (264, 821)), ("spot", (307, 821)),
        ("spot", (504, 811)), ("spot", (529, 807)),
        ("spot", (504, 879)), ("spot", (511, 904)),
        ("spot", (507, 1125)), ("spot", (514, 1141)),
        ("rail", [(254, 1186), (243, 1029), (379, 1020), (393, 1161)]),
        ("rail", [(268, 1241), (568, 1230)]),
        ("rail", [(707, 989), (700, 836), (900, 827)]),
        ("rail", [(654, 946), (671, 1121)]),
        ("spot", (654, 861)), ("spot", (657, 880)),
        ("spot", (707, 1068)), ("spot", (709, 1096)),
        # Vides sur double hauteur
        ("susp", (921, 1043), 50),
        ("susp", (429, 1466), 50),
        # Dégagement suite master
        ("spot", (843, 1225)), ("spot", (875, 1221)),
        ("spot", (1029, 1225)), ("spot", (1050, 1225)),
        ("spot", (693, 1246)), ("spot", (718, 1243)),
        # Salle de bain master
        ("etanche", (693, 1321)), ("etanche", (686, 1404)),
        # Suite master
        ("spot", (821, 1404)), ("spot", (825, 1425)),
        ("spot", (1046, 1393)), ("spot", (1050, 1418)),
        ("spot", (944, 1449)), ("spot", (954, 1449)),
        ("applique", (1109, 1498)),
        ("susp", (830, 1554), 20),
        ("spot", (826, 1583)), ("spot", (861, 1578)),
        ("spot", (1009, 1583)), ("spot", (1039, 1578)),
        ("note", [(952, 1472), (948, 1602)], "2m"),
        # Terrasse / balcon
        ("etanche", (1187, 1561)), ("etanche", (1192, 1526)),
        ("etanche", (1202, 1396)), ("etanche", (1202, 1361)),
        ("etanche", (1212, 1256)), ("etanche", (1214, 1221)),
    ],
)

# --------------------------------------------------------------------------
# DXF
# --------------------------------------------------------------------------
def make_blocks(doc):
    b = doc.blocks.new("PROJECTEUR")           # carré barré 30x30
    b.add_lwpolyline([(-15, -15), (15, -15), (15, 15), (-15, 15)], close=True)
    b.add_line((-15, -15), (15, 15)); b.add_line((-15, 15), (15, -15))

    b = doc.blocks.new("SPOT")                 # cercle Ø14
    b.add_circle((0, 0), 7)

    b = doc.blocks.new("SPOT_ETANCHE")         # carré 26 + cercle Ø14
    b.add_lwpolyline([(-13, -13), (13, -13), (13, 13), (-13, 13)], close=True)
    b.add_circle((0, 0), 7)

    b = doc.blocks.new("SUSPENSION")           # cercle barré, rayon 1 (mis à l'échelle)
    b.add_circle((0, 0), 1)
    k = 0.7071
    b.add_line((-k, -k), (k, k)); b.add_line((-k, k), (k, -k))

    b = doc.blocks.new("APPLIQUE")             # cercle barré + trait de fixation murale
    b.add_circle((0, 0), 12)
    b.add_line((-8.5, -8.5), (8.5, 8.5)); b.add_line((-8.5, 8.5), (8.5, -8.5))
    b.add_line((-18, -16), (18, -16))


def straighten(p, tol_deg=10):
    """Redresse les segments tracés à main levée : < tol_deg -> horizontal/vertical."""
    p = p.copy()
    for i in range(1, len(p)):
        dx, dy = p[i] - p[i - 1]
        ang = abs(np.degrees(np.arctan2(dy, dx))) % 180
        if min(ang, 180 - ang) < tol_deg:
            p[i, 1] = p[i - 1, 1]
        elif abs(ang - 90) < tol_deg:
            p[i, 0] = p[i - 1, 0]
    return p


def add_item(msp, H, it):
    kind = it[0]
    lay = {"layer": LAYER.get(kind, "E-ANNOTATION")}
    if kind in ("projecteur", "spot", "etanche", "applique"):
        x, y = apply(H, [it[1]])[0]
        name = {"projecteur": "PROJECTEUR", "spot": "SPOT",
                "etanche": "SPOT_ETANCHE", "applique": "APPLIQUE"}[kind]
        msp.add_blockref(name, (x, -y), dxfattribs=lay)
    elif kind == "susp":
        x, y = apply(H, [it[1]])[0]
        r = it[2]
        msp.add_blockref("SUSPENSION", (x, -y), dxfattribs={**lay, "xscale": r, "yscale": r})
    elif kind == "panel":
        u1, v1, u2, v2 = it[1]
        p = apply(H, [(u1, v1), (u2, v1), (u2, v2), (u1, v2)])
        msp.add_lwpolyline([(a, -b) for a, b in p], close=True, dxfattribs=lay)
    elif kind == "laser":
        u1, v1, u2, v2 = it[1]
        n = it[2]
        p = apply(H, [(u1, v1), (u2, v1), (u2, v2), (u1, v2)])
        pts = [(a, -b) for a, b in p]
        msp.add_lwpolyline(pts, close=True, dxfattribs=lay)
        # spots alignés dans le grand axe du boîtier
        c = np.array(pts)
        horiz = np.linalg.norm(c[1] - c[0]) >= np.linalg.norm(c[3] - c[0])
        a0 = (c[0] + c[3]) / 2 if horiz else (c[0] + c[1]) / 2
        a1 = (c[1] + c[2]) / 2 if horiz else (c[3] + c[2]) / 2
        for i in range(n):
            t = (i + 0.5) / n
            q = a0 + (a1 - a0) * t
            msp.add_circle((q[0], q[1]), 5, dxfattribs=lay)
    elif kind == "rail":
        p = straighten(apply(H, it[1]))
        msp.add_lwpolyline([(a, -b) for a, b in p],
                           dxfattribs={**lay, "const_width": 5})
    elif kind == "note":
        p = apply(H, it[1])
        msp.add_lwpolyline([(a, -b) for a, b in p], dxfattribs={"layer": "E-ANNOTATION"})
        if it[2]:
            m = p.mean(axis=0)
            msp.add_text(it[2], height=20, dxfattribs={"layer": "E-ANNOTATION"}).set_placement(
                (m[0], -m[1] + 15), align=TextEntityAlignment.BOTTOM_CENTER)


def draw_legend(msp, x0, y0, title, counts):
    msp.add_text(title, height=30, dxfattribs={"layer": "E-LEGENDE"}).set_placement((x0, y0))
    msp.add_text("LEGENDE", height=25, dxfattribs={"layer": "E-LEGENDE"}).set_placement((x0, y0 - 70))
    y = y0 - 140
    for key, layer, color, label in LEGEND:
        cx = x0 + 30
        a = {"layer": layer}
        if key == "projecteur":
            msp.add_blockref("PROJECTEUR", (cx, y), dxfattribs=a)
        elif key == "spot":
            msp.add_blockref("SPOT", (cx, y), dxfattribs=a)
        elif key == "etanche":
            msp.add_blockref("SPOT_ETANCHE", (cx, y), dxfattribs=a)
        elif key == "laser":
            msp.add_lwpolyline([(cx - 35, y - 9), (cx + 35, y - 9), (cx + 35, y + 9), (cx - 35, y + 9)],
                               close=True, dxfattribs=a)
            for dx in (-22, 0, 22):
                msp.add_circle((cx + dx, y), 5, dxfattribs=a)
        elif key == "rail":
            msp.add_lwpolyline([(cx - 35, y), (cx + 35, y)], dxfattribs={**a, "const_width": 5})
        elif key == "susp":
            msp.add_blockref("SUSPENSION", (cx, y), dxfattribs={**a, "xscale": 18, "yscale": 18})
        elif key == "panel":
            msp.add_lwpolyline([(cx - 18, y - 18), (cx + 18, y - 18), (cx + 18, y + 18), (cx - 18, y + 18)],
                               close=True, dxfattribs=a)
        elif key == "applique":
            msp.add_blockref("APPLIQUE", (cx, y), dxfattribs=a)
        msp.add_text(f"{label}  ({counts.get(key, 0)})", height=20,
                     dxfattribs={"layer": "E-LEGENDE"}).set_placement(
            (x0 + 90, y), align=TextEntityAlignment.MIDDLE_LEFT)
        y -= 70


EXPORT = {}


def export_level(level, H):
    """Coordonnées réelles en mètres, Y vers le haut (repère ArchiCAD), pour le
    script de placement ArchiCAD (archicad/place_in_archicad.py)."""
    def m(p):
        return [round(float(p[0]) / 100, 4), round(float(-p[1]) / 100, 4)]

    items = []
    for it in level["items"]:
        k = it[0]
        if k in ("projecteur", "spot", "etanche", "applique"):
            items.append({"type": k, "pos": m(apply(H, [it[1]])[0])})
        elif k == "susp":
            items.append({"type": k, "pos": m(apply(H, [it[1]])[0]), "radius": it[2] / 100})
        elif k in ("panel", "laser"):
            u1, v1, u2, v2 = it[1]
            c = apply(H, [(u1, v1), (u2, v1), (u2, v2), (u1, v2)])
            a, b = np.linalg.norm(c[1] - c[0]), np.linalg.norm(c[3] - c[0])
            d = (c[1] - c[0]) if a >= b else (c[0] - c[3])
            ang = float(np.arctan2(-d[1], d[0]))
            ang = (ang + np.pi / 2) % np.pi - np.pi / 2  # dans ]-90°, 90°]
            e = {"type": k, "pos": m(c.mean(axis=0)), "length": round(max(a, b) / 100, 3),
                 "width": round(min(a, b) / 100, 3), "angle": round(ang, 4)}
            if k == "laser":
                e["spots"] = it[2]
            items.append(e)
        elif k == "rail":
            items.append({"type": k, "points": [m(p) for p in straighten(apply(H, it[1]))]})
        elif k == "note":
            items.append({"type": k, "points": [m(p) for p in apply(H, it[1])], "text": it[2]})
    e = apply(H, level["elevator"])
    EXPORT[level["name"]] = {
        "title": level["title"],
        # coins de la cage d'ascenseur vus en plan : bas-gauche, bas-droite, haut-droite, haut-gauche
        "elevator": [m(e[3]), m(e[2]), m(e[1]), m(e[0])],
        "items": items,
    }


def build(level):
    photo = os.path.join(HERE, level["photo"])
    img = cv2.imread(photo)
    if level["rotate180"]:
        img = cv2.rotate(img, cv2.ROTATE_180)

    ref_lines = []
    if "frame" in level:
        hgt = solve_height(level["frame"], level["frame_w"], level["ref_rect"], *level["ref_wh"])
        H = homography_rect(level["frame"], level["frame_w"], hgt)
        W, Hh = level["frame_w"], hgt
        if "building" in level:
            # Papier gondolé : on recale sur l'enveloppe du bâtiment (murs
            # orthogonaux) en gardant l'échelle moyenne issue du cadre.
            b = apply(H, level["building"])
            bw = (np.linalg.norm(b[1] - b[0]) + np.linalg.norm(b[2] - b[3])) / 2
            bh = (np.linalg.norm(b[3] - b[0]) + np.linalg.norm(b[2] - b[1])) / 2
            x0, y0 = b[0]
            src = np.float32(level["building"])
            dst = np.float32([[x0, y0], [x0 + bw, y0], [x0 + bw, y0 + bh], [x0, y0 + bh]])
            H = cv2.getPerspectiveTransform(src, dst)
            ref_lines.append([(x0, y0), (x0 + bw, y0), (x0 + bw, y0 + bh), (x0, y0 + bh), (x0, y0)])
        ref_lines.append([(0, 0), (W, 0), (W, hgt), (0, hgt), (0, 0)])
    else:
        H = homography_from_dims(level["xticks"], level["yticks"],
                                 level["y_of_xline"], level["x_of_yline"])
        xs = [t[2] for t in level["xticks"]]; ys = [t[2] for t in level["yticks"]]
        W, Hh = max(xs) + 150, max(ys) + 100
        ref_lines.append([(x, level["y_of_xline"]) for x in (min(xs), max(xs))])
        ref_lines.append([(level["x_of_yline"], y) for y in (min(ys), max(ys))])
        for x in xs:
            ref_lines.append([(x, level["y_of_xline"] - 10), (x, level["y_of_xline"] + 10)])
        for y in ys:
            ref_lines.append([(level["x_of_yline"] - 10, y), (level["x_of_yline"] + 10, y)])

    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 5  # centimètres
    doc.header["$MEASUREMENT"] = 1
    for key, layer, color, label in LEGEND:
        doc.layers.add(layer, color=color)
    doc.layers.add("E-ANNOTATION", color=8)
    doc.layers.add("E-LEGENDE", color=7)
    doc.layers.add("REF-CALAGE", color=9, linetype="DASHED")
    make_blocks(doc)
    msp = doc.modelspace()

    counts = {}
    for it in level["items"]:
        add_item(msp, H, it)
        counts[it[0]] = counts.get(it[0], 0) + 1
    if "elevator" in level:
        e = apply(H, level["elevator"])
        msp.add_lwpolyline([(a, -b) for a, b in e], close=True, dxfattribs={"layer": "REF-CALAGE"})
        c = e.mean(axis=0)
        msp.add_text("ASCENSEUR - repere de calage", height=15,
                     dxfattribs={"layer": "REF-CALAGE"}).set_placement(
            (c[0], -c[1]), align=TextEntityAlignment.MIDDLE_CENTER)
    for pl in ref_lines:
        msp.add_lwpolyline([(a, -b) for a, b in pl], dxfattribs={"layer": "REF-CALAGE"})
    draw_legend(msp, W + 150, 0, level["title"], counts)

    out = os.path.join(OUT_DXF, f"reperage_electrique_{level['name']}.dxf")
    doc.saveas(out)
    export_level(level, H)

    # ---- aperçu : photo redressée + symboles superposés -------------------
    s = 0.5  # px par cm
    pad = 60
    T = np.array([[s, 0, pad], [0, s, pad], [0, 0, 1]], float)
    size = (int(W * s + 2 * pad), int(Hh * s + 2 * pad))
    warped = cv2.warpPerspective(img, T @ H, size, borderValue=(255, 255, 255))
    warped = cv2.addWeighted(warped, 0.55, np.full_like(warped, 255), 0.45, 0)
    col = {"projecteur": (0, 0, 220), "spot": (220, 0, 0), "etanche": (200, 160, 0),
           "laser": (200, 0, 200), "rail": (0, 160, 0), "susp": (0, 110, 230),
           "panel": (120, 60, 0), "applique": (0, 170, 220), "note": (90, 90, 90)}

    def P(pt):
        q = apply(T @ H, [pt])[0]
        return int(round(q[0])), int(round(q[1]))

    for it in level["items"]:
        k = it[0]; c = col[k]
        if k in ("spot",):
            cv2.circle(warped, P(it[1]), 4, c, 2)
        elif k in ("projecteur", "etanche"):
            x, y = P(it[1]); cv2.rectangle(warped, (x - 7, y - 7), (x + 7, y + 7), c, 2)
            if k == "projecteur":
                cv2.line(warped, (x - 7, y - 7), (x + 7, y + 7), c, 2); cv2.line(warped, (x - 7, y + 7), (x + 7, y - 7), c, 2)
            else:
                cv2.circle(warped, (x, y), 3, c, 1)
        elif k == "applique":
            x, y = P(it[1]); cv2.circle(warped, (x, y), 6, c, 2); cv2.line(warped, (x - 9, y + 8), (x + 9, y + 8), c, 2)
        elif k == "susp":
            x, y = P(it[1]); r = max(6, int(it[2] * s)); cv2.circle(warped, (x, y), r, c, 2)
            cv2.line(warped, (x - int(r * .7), y - int(r * .7)), (x + int(r * .7), y + int(r * .7)), c, 2)
            cv2.line(warped, (x - int(r * .7), y + int(r * .7)), (x + int(r * .7), y - int(r * .7)), c, 2)
        elif k in ("panel", "laser"):
            u1, v1, u2, v2 = it[1]
            pts = np.array([P((u1, v1)), P((u2, v1)), P((u2, v2)), P((u1, v2))], np.int32)
            cv2.polylines(warped, [pts], True, c, 2)
        elif k in ("rail", "note"):
            pts = np.array([P(p) for p in it[1]], np.int32)
            cv2.polylines(warped, [pts], False, c, 3 if k == "rail" else 1)
    cv2.imwrite(os.path.join(OUT_PNG, f"apercu_{level['name']}.png"), warped)
    return out, counts, (W, Hh)


if __name__ == "__main__":
    os.makedirs(OUT_DXF, exist_ok=True); os.makedirs(OUT_PNG, exist_ok=True)
    for lvl in (RDC, SOUS_SOL, ETAGE):
        out, counts, wh = build(lvl)
        print(os.path.basename(out), f"{wh[0]:.0f}x{wh[1]:.0f} cm", counts)
    import json
    jout = os.path.join(HERE, "..", "archicad", "reperage_data.json")
    os.makedirs(os.path.dirname(jout), exist_ok=True)
    with open(jout, "w", encoding="utf-8") as f:
        json.dump(EXPORT, f, ensure_ascii=False, indent=1)
    print("->", os.path.normpath(jout))
