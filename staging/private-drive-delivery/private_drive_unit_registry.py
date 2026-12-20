"""Staging-only, opt-in registry for the verified RPH ZIP 'tahun-unit' cohort.

The existing route still owns authorization, catalogue readiness and quota.
Drive IDs belong in server-only configuration, not in this source or the UI.
"""
from types import MappingProxyType

from private_drive_assets import ApprovedBlob, Unavailable

UNIT_PINS = MappingProxyType({
    ("kp2027", "1", "ALAM_KP2027"): (3427521, "fd04f441bd543ee5b0825320cfd91b607d75dc4874df712d9a880b683835fbdd"),
    ("kp2027", "1", "BM_SK_KP2027"): (6417775, "6229acf6deacbbac19a202e7029b12b118d06e7b26802f3fb643be906c08c338"),
    ("kp2027", "1", "ENGLISH_SK_KP2027_V2"): (5500975, "a988a0026485ea0bf75618a161f247a653791a97fb4e5c43785d19b6b91a6cbd"),
    ("kp2027", "1", "ENGLISH_SK_KP2027"): (5462991, "6be6e6ce3257f1a76eaa7e67416f431d7709220718a3262c968ba7723f4b08e3"),
    ("kp2027", "1", "MATH_KP2027"): (4577616, "ea796dbd2848063734bd308736e6136193dfc04015a7aa027131e0ff8fc5d095"),
    ("kp2027", "1", "MORAL_KP2027"): (4063013, "f77dd034784b017f468f9ec3b1f8f8ce0a6fceb25c66f6a12d5504e6d8f08a5d"),
    ("kp2027", "1", "PI_KP2027"): (4104365, "5bd091fac32fbced885d3687f506557d6b3e7072df8eb227f84ab71fcc7bd047"),
    ("kp2027", "1", "PJ_KP2027"): (3464377, "93a0efadfe426cda619514a1c59fc6260a1212190acf14b2d193faca8044273c"),
    ("kssr", "2", "ARAB"): (2191818, "d569383637e85f9473dbb70d1db26825b80c2c1c41fa934728fa1b41f3fc0836"),
    ("kssr", "2", "MATH"): (4114397, "ff940a3b4aedb1e0107aa8a6ac5dde4ecd817e7a59b9705fe99a0ff75ea6e7f5"),
    ("kssr", "3", "ARAB"): (2190249, "71f7841002b77323f0ccbcf2941a569f156a6eb7ac4340a5182f3a4c1aff67b4"),
    ("kssr", "3", "MATH"): (4122367, "c4596336dcc724e472a2ade27c698472f5466bd1a5c77f03ab1b40405a692fd1"),
    ("kssr", "4", "ARAB"): (2117744, "3f7c9f38504d3471dc394c4bb230e5decaa2bde0a39dd0f7e522075995b33cc8"),
    ("kssr", "4", "MATH"): (4353802, "451bfbb40d4a1b5911f8d80f1ab1658a98a58c88ebe33260bde3c91437e49511"),
    ("kssr", "4", "RBT"): (1152678, "81f3d8fcae310c00b16b484c63517c2acc8548e490e7a16cf9cc7b9b4959feb3"),
    ("kssr", "5", "ARAB"): (2193996, "a2c4c4d62588263b0e747ecb4d4cd0877aa6cfa71c0aeecb7d6d8167d32b6ef6"),
    ("kssr", "5", "MATH"): (4344947, "93fd892591baa7908cb0c4cd6e626a988c3dd403405af5e400f6f6bc6dbe30d3"),
    ("kssr", "5", "RBT"): (1151508, "5a3292203f26e217d86bd8e5436e37ca39802caabccd49eeb2448493bf18b6c5"),
    ("kssr", "6", "ARAB"): (2194981, "18ade39b24fb918726bdb3f086440b86f3d9b617710cd59ed862fa82b77c404e"),
    ("kssr", "6", "MATH"): (4347350, "748793f28fdb76f986f364b4b6ea78c84b78f30bf60080ff39e2f615cafc8498"),
    ("kssr", "6", "RBT"): (1150762, "33c0f121cef226ac306bb25a60477bf8591cdddcb498133cf18bef68a4a67ef2"),
})


def load_unit_registry(records):
    """Resolve only explicitly configured, exact approved archives.

    Input rows (selection, file_id) come from private server configuration.
    Fail the entire enablement on duplicate rows or an unexpected SKU.
    An empty registry performs no cutover.
    """
    registry = {}
    used_ids = set()
    for selection, file_id in records:
        key = tuple(selection)
        if key not in UNIT_PINS or key in registry or file_id in used_ids:
            raise ValueError("invalid configured unit archive")
        size, digest = UNIT_PINS[key]
        ApprovedBlob(file_id, "archive.zip", size, digest)
        registry[key] = file_id
        used_ids.add(file_id)
    return MappingProxyType(registry)


def resolve_unit_blob(registry, selection, layout, filename, size, digest):
    """Return None if unconfigured; raise if the selected live edition differs.

    Call with the server-resolved SKU and exact layout after access checks.
    An opted-in archive with a mismatched catalogue must never fall back to
    a different file. The frontend cannot pass a Drive ID or filename.
    """
    if layout != "tahun-unit" or selection not in registry:
        return None
    pin = UNIT_PINS.get(selection)
    if pin != (size, digest):
        raise Unavailable("Bahan belum tersedia")
    try:
        return ApprovedBlob(registry[selection], filename, size, digest)
    except ValueError:
        raise Unavailable("Bahan belum tersedia") from None
