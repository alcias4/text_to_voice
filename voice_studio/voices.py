"""Static voice catalogue, grouped by language, accent and category."""
VOICES = {
    "es": {
        "México": {
            "hombre": ["Lalo", "Aldo", "Yael", "Ulises", "Leonel", "Nico"],
            "mujer": ["Rebeca", "Regina", "Danae", "Azucena", "Jimena", "Ximena"],
        },
        "España": {
            "hombre": ["Marcos", "Borja", "Iker", "Nuno", "Izan", "Guillermo"],
            "mujer": ["Noa", "Lucía-Sol", "Candela", "Celia", "Alba", "Alicia", "Nerea"],
        },
    },
    "en": {
        "Estados Unidos": {
            "hombre": ["Easton", "Micah", "Trevor", "Russell", "Preston", "Miles"],
            "mujer": ["Zoey", "Juniper", "Everly", "Harper", "Hadley", "Delia"],
        },
        "Reino Unido": {
            "hombre": ["Alfie", "Hugh", "Edwin", "Spencer", "Toby", "Teddy"],
            "mujer": ["Maeve", "Freya", "Pippa", "Elodie-Rose", "Imogen", "Lottie", "Bryony"],
        },
        "Personajes": {"personajes": ["Captain Silas Blackwater", "Morwenna of the Deep", "Old Mortlake", "Azgorath", "Fennick the Young Elf", "The Thing Under the Stairs", "Vyrmathrax the Ancient", "Grub the Ogre", "Master Aldric", "The Snow Queen", "Sir Bramwell", "Fairy Godmother"]},
    },
}
MODELS = {
    "es": {"Phonon 40M ES · Q8": "hf://gradium/phonon-40m-es"},
    "en": {"Phonon 31M EN · Q8": "hf://gradium/phonon-31m-en", "Phonon 40M EN · Q8": "hf://gradium/phonon-40m-en"},
}
