"""Inscription anchors for raw CDLI records and the compact release input."""
from hashlib import sha256

# Full ATF digests for the particular readings checked against the October
# source. The compact input stores the same digest in inscription.profile.
DIGESTS = {
    100918: "b89ccdc230d309b50c7d7f9934784095308c2b86c0b6ac8d553664a0fce5ec69",
    100919: "d07ee73bfe9543121f3f35ed1116d933f103727a2c3b0c9cd7d2a822050e4c7e",
    108474: "0f54d51b6a084a7f2ede4ce36f6b7aec2f72326706101b43518b94c7b709e090",
    108475: "a29d37ba19e6de923f28bfdf3a55ad87053691ba0ed1d865355430ad74ef907a",
    108575: "e06c464eaa1f39506cc290efa2f4881cc25d0e8e4bf117dfb60d37e3570c16dc",
    114408: "0cf5e3863f606715ece85071a0f3e5da7d1e2606c9bf938750b2e35b3e276ca9",
    122928: "cf141f758af1c69c57804d8a1866c14dea5a80e88c314f716dfbddb90420f9b5",
    127604: "ecf19a30fda187a3273a6f0c1995f54955a9d3cd3f698b6029bbe1a0d2eb0494",
    127949: "f67ce1060e8c77bae5a9ee97a5fbfaca5f0e4b827e0dfd3a4e9c14f835c9f59e",
    127951: "4d38f7a10d0f254aeddedee3d6d0d45e965c379a3a1dbd4d079150421d2126e3",
    254349: "ce7c450b9eb6bc51e9ffe61ed44563dcee4d7ba11da17b025934eb5925e209a1",
    332631: "a8852432aa8d7af2b283f6158e8a558b952ee21ab17a3f4c69955ad934671b5f",
    361737: "08d6e5750128cb2136e488c81dcb7467f46ded98f058c195376089c94191013f",
    361738: "d9fcbda88f514641d42a0060daf215336cdf64f1a7687c1d4082857b5c55de82",
    361739: "06a6c7f5a0b521957787be0f3c1ca3016f41887ba258a9a7e0ad885d8f8428f6",
    361740: "ec8efaf93b5a23f2e3a5cbd99d6f439d37d0af2028299d0d456e1ebcf986a122",
}


def matches(row, *anchors):
    inscription = row["inscription"]
    if "atf" in inscription:
        text = inscription["atf"]
        return (sha256(text.encode()).hexdigest() == DIGESTS[row["id"]]
                and all(anchor in text for anchor in anchors))
    return inscription["profile"]["sha256"] == DIGESTS[row["id"]]
