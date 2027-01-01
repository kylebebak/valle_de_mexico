"""Hand-entered content: towns, peaks, labels, causeways. Positions are longitude, latitude."""

from typing import NamedTuple


class Peak(NamedTuple):
    name: str
    lon: float
    lat: float
    major: bool = False
    side: str = "E"


class ModernPlace(NamedTuple):
    name: str
    lon: float
    lat: float
    dx_mm: float  # label offset from the symbol; a thin line joins them when it is far
    dy_mm: float
    anchor: str
    dot: bool = False  # parks and the airport are drawn as their real shape instead


class Label(NamedTuple):
    """Text centered between two points and turned to follow them."""

    text: str
    lon_a: float
    lat_a: float
    lon_b: float
    lat_b: float
    size_mm: float


class Town(NamedTuple):
    name: str
    lon: float
    lat: float
    group: str
    rank: int  # 1 = Triple Alliance capital or Azcapotzalco, the earlier Tepanec capital; 2 = major; 3 = other
    side: str = "E"  # which side the label goes: N, E, S, W
    drop_mm: float = 0  # moves the label down
    modern: str = ""  # today's name, where it is well known and really different


class Route(NamedTuple):
    name: str
    points: list[tuple[float, float]]


# Positions from OpenStreetMap. Heights are read from the elevation data.
PEAKS: list[Peak] = [
    Peak("Popocatépetl", -98.6234, 19.0234, True),
    Peak("Iztaccíhuatl", -98.6408, 19.1761, True),
    Peak("Tláloc", -98.7117, 19.4131, True),
    Peak("Ajusco", -99.2581, 19.2073, True, "W"),
    # South and west rim
    Peak("Chichinauhtzin", -99.1356, 19.0894, side="S"),
    Peak("Pelado", -99.2171, 19.1510, side="W"),
    Peak("Cuauhtzin", -99.1076, 19.1556),
    Peak("Volcán Tláloc", -99.0335, 19.1100, side="S"),
    Peak("Muñeco", -99.3424, 19.2413, side="W"),
    Peak("La Campana", -99.4013, 19.3500, side="W"),
    Peak("La Catedral", -99.5203, 19.5508, side="S"),
    Peak("Alcaparrosa", -99.3140, 19.7434, side="W"),
    Peak("Sincoque", -99.2487, 19.8540, side="N"),
    # North and east rim
    Peak("Cerro Grande", -98.8602, 20.0845),
    Peak("Las Ventanas", -98.7350, 20.1851, side="W"),
    Peak("Las Navajas", -98.5509, 20.0843),
    Peak("El Agua", -98.3982, 19.9726, side="N"),
    Peak("Peña del Águila", -98.4256, 19.9198, side="S"),
    Peak("La Peñuela", -98.2475, 19.7713, side="W"),
    Peak("Peñón del Rosario", -98.2064, 19.6739, side="W"),
    Peak("Tezoyo", -98.2352, 19.5762, side="W"),
    Peak("San Nicolás", -98.4233, 19.5335, side="N"),
    Peak("Las Águilas", -98.5589, 19.4531, side="S"),
    Peak("Telapón", -98.7198, 19.3709),
    Peak("Papayo", -98.6986, 19.3077),
    # Inside the basin
    Peak("Xihuingo", -98.5370, 19.8317),
    Peak("Cerro Gordo", -98.8219, 19.7517, side="N"),
    Peak("Xoconoch", -98.8413, 19.6349),
    Peak("Tres Padres", -99.1162, 19.5955, side="N"),
    Peak("Cerro de la Estrella", -99.0905, 19.3438),
    Peak("Tetlalmanche", -98.9998, 19.3251, side="N"),
    Peak("El Pino", -98.9150, 19.3470),
    Peak("Teuhtli", -99.0306, 19.2236, side="S"),
]

RANGES: list[Label] = [
    Label("SIERRA NEVADA", -98.610, 19.345, -98.555, 19.195, 12),
    Label("SIERRA DE LAS CRUCES", -99.545, 19.440, -99.440, 19.210, 12),
    Label("SIERRA DE MONTE ALTO", -99.560, 19.620, -99.390, 19.775, 8.5),
    Label("SIERRA DE TEPOTZOTLÁN", -99.300, 19.915, -99.060, 19.905, 8.5),
    Label("SIERRA DE TEZONTLALPAN", -99.030, 19.965, -98.850, 20.130, 8.5),
    Label("SIERRA DE PACHUCA", -98.690, 20.215, -98.510, 20.110, 9),
    Label("SIERRA DE CALPULALPAN", -98.530, 19.425, -98.260, 19.425, 8.5),
    Label("SIERRA DEL AJUSCO", -99.365, 19.165, -99.255, 19.085, 7),
    Label("SIERRA DE CHICHINAUHTZIN", -99.020, 19.040, -98.720, 19.035, 9),
]

LAKE_LABELS: list[Label] = [
    Label("Lago de Texcoco", -99.050, 19.545, -98.910, 19.545, 12),
    Label("Lago de Xaltocan", -99.085, 19.688, -99.000, 19.688, 5),
    Label("Lago de Zumpango", -99.170, 19.765, -99.088, 19.765, 4.4),
    Label("Lago de Xochimilco", -99.100, 19.289, -99.020, 19.289, 5),
    Label("Lago de Chalco", -98.985, 19.283, -98.925, 19.283, 5),
]

BORDER_LABELS: list[tuple[Label, str]] = [
    (Label("México-Tenochtitlan", -99.290, 19.545, -99.200, 19.535, 7), "mexica"),
    (Label("Tlacopan", -99.285, 19.455, -99.235, 19.440, 7), "tepaneca"),
    (Label("Texcoco", -98.800, 19.480, -98.740, 19.480, 7), "acolhua"),
]
BASIN_LABEL_AT = (-98.395, 19.625)

MODERN_PLACES: list[ModernPlace] = [
    ModernPlace("Zócalo", -99.1331, 19.4326, 9, 20, "start", True),
    ModernPlace("AICM", -99.0721, 19.4361, 0, -7.5, "middle"),
    ModernPlace("Villa Olímpica", -99.1855, 19.2990, -2.4, 1.6, "end", True),
    ModernPlace("Alameda", -99.1439, 19.4350, -3, 12, "end", True),
    ModernPlace("Parque\nMéxico", -99.1695, 19.4123, 2.4, 0.4, "start"),
    ModernPlace("Viveros", -99.1773, 19.3540, -1.2, 1.6, "end"),
    ModernPlace("Chapultepec", -99.1990, 19.4280, 0, -1.5, "middle"),
    ModernPlace("Bosque de Tlalpan", -99.2010, 19.2861, 0, 5, "middle"),
    ModernPlace("Desierto de\nlos Leones", -99.3135, 19.2870, 0, 0, "middle"),
    ModernPlace("Milpa Alta", -99.0232, 19.1911, 2.4, 1.6, "start", True),
    ModernPlace("Ex convento", -99.3103, 19.3135, 2.2, 1.6, "start", True),
]

AVENUE_LABELS: list[Label] = [
    Label("Reforma", -99.2264, 19.4102, -99.2192, 19.4251, 3.9),
    Label("Insurgentes Sur", -99.1745, 19.3690, -99.1665, 19.3940, 3.9),
    Label("Av. de los Insurgentes", -99.1460, 19.4690, -99.1230, 19.4960, 3.9),
    Label("Calzada de Tlalpan", -99.1325, 19.2935, -99.1310, 19.3245, 3.9),
    Label("Calz. México-Tacuba", -99.1850, 19.4590, -99.1560, 19.4460, 3.7),
]

# Group assignments follow the usual broad scheme for around 1519 and are simplified: see README.
NAME_BY_GROUP: dict[str, str] = {
    "mexica": "Mexica",
    "tepaneca": "Tepaneca",
    "acolhua": "Acolhua",
    "culhua": "Culhua",
    "xochimilca": "Xochimilca",
    "cuitlahuaca": "Cuitlahuaca y Mixquica",
    "chalca": "Chalca",
    "norte": "Norte, otomí y mixto",
}

TOWNS: list[Town] = [
    Town("Tenochtitlan", -99.1314, 19.4351, "mexica", 1, "E", 9),
    Town("Tlatelolco", -99.1377, 19.4513, "mexica", 2, "E"),
    Town("Tepeyacac", -99.1179, 19.4849, "mexica", 3, "E", modern="La Villa"),
    Town("Ecatepec", -99.0461, 19.6041, "mexica", 2, "W"),
    Town("Tlacopan", -99.1907, 19.4554, "tepaneca", 1, "W", modern="Tacuba"),
    Town("Azcapotzalco", -99.1850, 19.4840, "tepaneca", 1, "W"),
    Town("Tenayuca", -99.1680, 19.5322, "tepaneca", 3, "W"),
    Town("Atlacuihuayan", -99.1877, 19.4009, "tepaneca", 3, "W", 2.6, modern="Tacubaya"),
    Town("Mixcoac", -99.1898, 19.3830, "tepaneca", 3, "W"),
    Town("Coyoacan", -99.1636, 19.3492, "tepaneca", 2, "W", 4.2),
    Town("Tultitlan", -99.1690, 19.6450, "tepaneca", 3, "W"),
    Town("Cuauhtitlan", -99.1790, 19.6710, "tepaneca", 2, "W"),
    Town("Tepotzotlan", -99.2231, 19.7173, "tepaneca", 3, "W"),
    Town("Huitzilopochco", -99.1488, 19.3550, "culhua", 3, "N", modern="Churubusco"),
    Town("Mexicaltzinco", -99.1227, 19.3577, "culhua", 3, "S"),
    Town("Iztapalapan", -99.0930, 19.3583, "culhua", 2, "E"),
    Town("Culhuacan", -99.1079, 19.3400, "culhua", 2, "W"),
    Town("Texcoco", -98.8836, 19.5135, "acolhua", 1, "E"),
    Town("Huexotla", -98.8727, 19.4786, "acolhua", 3, "E"),
    Town("Coatlinchan", -98.8729, 19.4513, "acolhua", 3, "E"),
    Town("Chimalhuacan", -98.9471, 19.4180, "acolhua", 3, "E"),
    Town("Acolman", -98.9110, 19.6380, "acolhua", 3, "E"),
    Town("Tepexpan", -98.9360, 19.6144, "acolhua", 3, "E"),
    Town("Chiconautla", -98.9983, 19.6302, "acolhua", 3, "N"),
    Town("Teotihuacan", -98.8757, 19.6875, "acolhua", 2, "E"),
    Town("Otompan", -98.7584, 19.6992, "acolhua", 2, "E", modern="Otumba"),
    Town("Tepetlaoztoc", -98.8188, 19.5734, "acolhua", 3, "E"),
    Town("Xochimilco", -99.1018, 19.2629, "xochimilca", 2, "S"),
    Town("Cuitlahuac", -99.0047, 19.2691, "cuitlahuaca", 2, "S", modern="Tláhuac"),
    Town("Mixquic", -98.9647, 19.2248, "cuitlahuaca", 3, "S"),
    Town("Xico", -98.9304, 19.2704, "chalca", 3, "S"),
    Town("Chalco", -98.8958, 19.2612, "chalca", 2, "E"),
    Town("Ixtapaluca", -98.8835, 19.3152, "chalca", 3, "E"),
    Town("Tlalmanalco", -98.8020, 19.2040, "chalca", 2, "W"),
    Town("Amaquemecan", -98.7696, 19.1256, "chalca", 2, "W", modern="Amecameca"),
    Town("Tenanco", -98.8784, 19.1493, "chalca", 3, "W"),
    Town("Xaltocan", -99.0503, 19.7200, "norte", 2, "E"),
    Town("Tzompanco", -99.1007, 19.7973, "norte", 3, "E", modern="Zumpango"),
    Town("Tepoztlan", -99.0998, 18.9861, "xochimilca", 2, "E"),
    Town("Pachuca", -98.7400, 20.1270, "norte", 3, "W"),
]

# Traced from the streets that replaced them: Misterios, Tacuba and San Cosme, Vallejo, Flores Magón and Camarones,
# Tlalpan and Ermita-Iztapalapa.
ROUTES: list[Route] = [
    Route(
        "Calzada de Tepeyacac",
        [
            (-99.1377, 19.4513),
            (-99.131, 19.4531),
            (-99.1264, 19.4647),
            (-99.1243, 19.4704),
            (-99.119, 19.4842),
            (-99.1179, 19.4849),
        ],
    ),
    Route(
        "Calzada de Tlacopan",
        [
            (-99.133, 19.435),
            (-99.1365, 19.4355),
            (-99.1505, 19.4382),
            (-99.1555, 19.4397),
            (-99.1611, 19.442),
            (-99.1655, 19.4435),
            (-99.1711, 19.4482),
            (-99.1773, 19.4541),
            (-99.1829, 19.458),
            (-99.1882, 19.4594),
            (-99.1907, 19.4554),
        ],
    ),
    Route(
        "Calzada de Tenayuca",
        [
            (-99.1377, 19.4513),
            (-99.138, 19.4563),
            (-99.1434, 19.4665),
            (-99.1503, 19.4852),
            (-99.1589, 19.508),
            (-99.1648, 19.5216),
            (-99.168, 19.5322),
        ],
    ),
    Route(
        "Calzada de Azcapotzalco",
        [
            (-99.1377, 19.4513),
            (-99.1458, 19.4524),
            (-99.1525, 19.4541),
            (-99.1639, 19.4558),
            (-99.1683, 19.4567),
            (-99.1711, 19.4621),
            (-99.1762, 19.4684),
            (-99.1819, 19.4742),
            (-99.1847, 19.4777),
            (-99.185, 19.484),
        ],
    ),
    Route(
        "Calzada de Iztapalapan",
        [
            (-99.133, 19.432),
            (-99.138, 19.396),
            (-99.141, 19.37),
            (-99.1428, 19.3595),
            (-99.1336, 19.3589),
            (-99.1227, 19.3577),
            (-99.1005, 19.3562),
            (-99.093, 19.3583),
        ],
    ),
    Route("Ramal de Coyoacan", [(-99.1428, 19.3595), (-99.1488, 19.355), (-99.1636, 19.3492)]),
]

# The cross-section: over Muñeco (highest point of Las Cruces), Tenochtitlan, Iztaccíhuatl and a little beyond
SECTION: list[tuple[float, float]] = [
    (-99.365, 19.226),
    (-99.3424, 19.2413),
    (-99.1314, 19.4351),
    (-98.6408, 19.1761),
    (-98.575, 19.144),
]
