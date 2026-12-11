"""Banderas de las selecciones (solo presentacion).

Codigo ISO 3166 (o subdivision de flag-icons) por nombre del dataset. Los archivos SVG
son de flag-icons (MIT, ver estaticos/banderas/LICENCIA.txt). Un equipo que no esta en la
tabla se muestra sin bandera: regiones sin estado propio o cuya bandera de juego no es la
del territorio (por ejemplo, Taiwan juega como China Taipei).
"""

CODIGOS: dict[str, str] = {
    "Afghanistan": "af", "Albania": "al", "Algeria": "dz", "American Samoa": "as",
    "Andorra": "ad", "Angola": "ao", "Anguilla": "ai", "Antigua and Barbuda": "ag",
    "Argentina": "ar", "Armenia": "am", "Aruba": "aw", "Australia": "au", "Austria": "at",
    "Azerbaijan": "az", "Bahamas": "bs", "Bahrain": "bh", "Bangladesh": "bd",
    "Barbados": "bb", "Belarus": "by", "Belgium": "be", "Belize": "bz", "Benin": "bj",
    "Bermuda": "bm", "Bhutan": "bt", "Bolivia": "bo", "Bonaire": "bq",
    "Bosnia and Herzegovina": "ba", "Botswana": "bw", "Brazil": "br",
    "British Virgin Islands": "vg", "Brunei": "bn", "Bulgaria": "bg", "Burkina Faso": "bf",
    "Burundi": "bi", "Cambodia": "kh", "Cameroon": "cm", "Canada": "ca", "Cape Verde": "cv",
    "Cayman Islands": "ky", "Central African Republic": "cf", "Chad": "td", "Chile": "cl",
    "China": "cn", "Colombia": "co", "Comoros": "km", "Congo": "cg", "Cook Islands": "ck",
    "Costa Rica": "cr", "Croatia": "hr", "Cuba": "cu", "Curaçao": "cw", "Cyprus": "cy",
    "Czech Republic": "cz", "DR Congo": "cd", "Denmark": "dk", "Djibouti": "dj",
    "Dominica": "dm", "Dominican Republic": "do", "Ecuador": "ec", "Egypt": "eg",
    "El Salvador": "sv", "England": "gb-eng", "Equatorial Guinea": "gq", "Eritrea": "er",
    "Estonia": "ee", "Eswatini": "sz", "Ethiopia": "et", "Falkland Islands": "fk",
    "Faroe Islands": "fo", "Fiji": "fj", "Finland": "fi", "France": "fr",
    "French Guiana": "gf", "Gabon": "ga", "Gambia": "gm", "Georgia": "ge", "Germany": "de",
    "Ghana": "gh", "Gibraltar": "gi", "Greece": "gr", "Greenland": "gl", "Grenada": "gd",
    "Guadeloupe": "gp", "Guam": "gu", "Guatemala": "gt", "Guernsey": "gg", "Guinea": "gn",
    "Guinea-Bissau": "gw", "Guyana": "gy", "Haiti": "ht", "Honduras": "hn",
    "Hong Kong": "hk", "Hungary": "hu", "Iceland": "is", "India": "in", "Indonesia": "id",
    "Iran": "ir", "Iraq": "iq", "Isle of Man": "im", "Israel": "il", "Italy": "it",
    "Ivory Coast": "ci", "Jamaica": "jm", "Japan": "jp", "Jersey": "je", "Jordan": "jo",
    "Kazakhstan": "kz", "Kenya": "ke", "Kosovo": "xk", "Kuwait": "kw", "Kyrgyzstan": "kg",
    "Laos": "la", "Latvia": "lv", "Lebanon": "lb", "Lesotho": "ls", "Liberia": "lr",
    "Libya": "ly", "Liechtenstein": "li", "Lithuania": "lt", "Luxembourg": "lu",
    "Macau": "mo", "Madagascar": "mg", "Malawi": "mw", "Malaysia": "my", "Maldives": "mv",
    "Mali": "ml", "Malta": "mt", "Marshall Islands": "mh", "Martinique": "mq",
    "Mauritania": "mr", "Mauritius": "mu", "Mayotte": "yt", "Mexico": "mx", "Moldova": "md",
    "Mongolia": "mn", "Montenegro": "me", "Montserrat": "ms", "Morocco": "ma",
    "Mozambique": "mz", "Myanmar": "mm", "Namibia": "na", "Nepal": "np",
    "Netherlands": "nl", "New Caledonia": "nc", "New Zealand": "nz", "Nicaragua": "ni",
    "Niger": "ne", "Nigeria": "ng", "North Korea": "kp", "North Macedonia": "mk",
    "Northern Ireland": "gb-nir", "Northern Mariana Islands": "mp", "Norway": "no",
    "Oman": "om", "Pakistan": "pk", "Palestine": "ps", "Panama": "pa",
    "Papua New Guinea": "pg", "Paraguay": "py", "Peru": "pe", "Philippines": "ph",
    "Poland": "pl", "Portugal": "pt", "Puerto Rico": "pr", "Qatar": "qa",
    "Republic of Ireland": "ie", "Romania": "ro", "Russia": "ru", "Rwanda": "rw",
    "Réunion": "re", "Saint Barthélemy": "bl", "Saint Helena": "sh",
    "Saint Kitts and Nevis": "kn", "Saint Lucia": "lc", "Saint Martin": "mf",
    "Saint Vincent and the Grenadines": "vc", "Samoa": "ws", "San Marino": "sm",
    "Saudi Arabia": "sa", "Scotland": "gb-sct", "Senegal": "sn", "Serbia": "rs",
    "Seychelles": "sc", "Sierra Leone": "sl", "Singapore": "sg", "Sint Maarten": "sx",
    "Slovakia": "sk", "Slovenia": "si", "Solomon Islands": "sb", "Somalia": "so",
    "South Africa": "za", "South Korea": "kr", "South Sudan": "ss", "Spain": "es",
    "Sri Lanka": "lk", "Sudan": "sd", "Suriname": "sr", "Sweden": "se",
    "Switzerland": "ch", "Syria": "sy", "São Tomé and Príncipe": "st", "Tahiti": "pf",
    "Tajikistan": "tj", "Tanzania": "tz", "Thailand": "th", "Timor-Leste": "tl",
    "Togo": "tg", "Tonga": "to", "Trinidad and Tobago": "tt", "Tunisia": "tn",
    "Turkey": "tr", "Turkmenistan": "tm", "Turks and Caicos Islands": "tc", "Tuvalu": "tv",
    "Uganda": "ug", "Ukraine": "ua", "United Arab Emirates": "ae", "United States": "us",
    "United States Virgin Islands": "vi", "Uruguay": "uy", "Uzbekistan": "uz",
    "Vanuatu": "vu", "Venezuela": "ve", "Vietnam": "vn", "Wales": "gb-wls",
    "Yemen": "ye", "Zambia": "zm", "Zimbabwe": "zw", "Åland Islands": "ax",
}  # fmt: skip


def codigo_bandera(nombre: str) -> str | None:
    """Codigo del archivo de bandera del equipo, o None si no tiene."""
    return CODIGOS.get(nombre)
