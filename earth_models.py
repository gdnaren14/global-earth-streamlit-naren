import numpy as np
import io
import zipfile
import xml.etree.ElementTree as ET


def orbit(days):

    e = 0.0167
    a = 149597870.7
    period = 365.256

    m = 2 * np.pi * np.asarray(days) / period
    E = m.copy()

    for _ in range(8):
        E -= (
            E - e * np.sin(E) - m
        ) / (1 - e * np.cos(E))

    r = a * (1 - e * np.cos(E))

    x = a * (np.cos(E) - e)

    y = a * np.sqrt(
        1 - e * e
    ) * np.sin(E)

    velocity = np.sqrt(
        1.32712440018e11 * (2 / r - 1 / a)
    )

    return x, y, r, velocity


def insolation(lat, dec, r=1):

    p, d = np.radians(lat), np.radians(dec)

    h = np.arccos(
        np.clip(
            -np.tan(p) * np.tan(d),
            -1, 1
        )
    )

    return np.maximum(
        0,
        1361 / r**2 / np.pi * (
            h * np.sin(p) * np.sin(d)
            + np.cos(p) * np.cos(d) * np.sin(h)
        )
    )


def terminator(lat, lon):

    p, l = np.radians([lat, lon])

    t = np.linspace(
        0, 2 * np.pi, 361
    )

    v = np.outer(
        np.cos(t),
        [-np.sin(l), np.cos(l), 0]
    ) + np.outer(
        np.sin(t),
        [
            -np.sin(p) * np.cos(l),
            -np.sin(p) * np.sin(l),
            np.cos(p)
        ]
    )

    return (
        np.degrees(np.arcsin(v[:, 2])),
        np.degrees(
            np.arctan2(v[:, 1], v[:, 0])
        )
    )


def exports(name, features):

    ns = "http://www.opengis.net/kml/2.2"

    ET.register_namespace("", ns)

    def tag(s):
        return "{" + ns + "}" + s

    root = ET.Element(tag("kml"))

    doc = ET.SubElement(
        root, tag("Document")
    )

    ET.SubElement(
        doc, tag("name")
    ).text = name

    for label, kind, coords in features:

        p = ET.SubElement(
            doc, tag("Placemark")
        )

        ET.SubElement(
            p, tag("name")
        ).text = label

        g = ET.SubElement(p, tag(kind))

        ET.SubElement(
            g, tag("coordinates")
        ).text = " ".join(
            f"{x:.8f},{y:.8f},0"
            for x, y in coords
        )

    data = ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True
    )

    b = io.BytesIO()

    with zipfile.ZipFile(
        b, "w", zipfile.ZIP_DEFLATED
    ) as z:

        z.writestr("doc.kml", data)

    return data, b.getvalue()
