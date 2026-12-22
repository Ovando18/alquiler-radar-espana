"""
Hierarquia geográfica da Espanha: Comunidad Autónoma -> Provincia -> Municipio.

Só nomes. Nenhum preço fica aqui: preços de referência vivem em
``data/precos_referencia.json`` e só aparecem com fonte, link e data (ver ``core/references.py``).
"""

from __future__ import annotations

LOCATIONS: dict[str, dict[str, list[str]]] = {
    'Andalucía': {
        'Almería': ['Almería', 'El Ejido', 'Mojácar', 'Roquetas de Mar'],
        'Cádiz': ['Algeciras', 'Chiclana de la Frontera', 'Cádiz', 'El Puerto de Santa María', 'Jerez de la Frontera', 'San Fernando'],
        'Córdoba': ['Córdoba', 'Lucena', 'Puente Genil'],
        'Granada': ['Almuñécar', 'Armilla', 'Granada', 'Motril'],
        'Huelva': ['Huelva', 'Lepe', 'Punta Umbría'],
        'Jaén': ['Jaén', 'Linares', 'Úbeda'],
        'Málaga': ['Benalmádena', 'Estepona', 'Fuengirola', 'Marbella', 'Mijas', 'Málaga', 'Nerja', 'Ronda', 'Torremolinos', 'Vélez-Málaga'],
        'Sevilla': ['Alcalá de Guadaíra', 'Dos Hermanas', 'Mairena del Aljarafe', 'Sevilla', 'Utrera'],
    },
    'Aragón': {
        'Huesca': ['Huesca', 'Jaca', 'Monzón'],
        'Teruel': ['Alcañiz', 'Teruel'],
        'Zaragoza': ['Calatayud', 'Utebo', 'Zaragoza'],
    },
    'Canarias': {
        'Las Palmas': ['Arrecife', 'Las Palmas de Gran Canaria', 'Puerto del Rosario', 'San Bartolomé de Tirajana', 'Telde'],
        'Santa Cruz de Tenerife': ['Adeje', 'Arona', 'Puerto de la Cruz', 'San Cristóbal de La Laguna', 'Santa Cruz de Tenerife'],
    },
    'Cantabria': {
        'Cantabria': ['Castro-Urdiales', 'Laredo', 'Santander', 'Torrelavega'],
    },
    'Castilla y León': {
        'Burgos': ['Aranda de Duero', 'Burgos', 'Miranda de Ebro'],
        'León': ['León', 'Ponferrada'],
        'Palencia': ['Palencia'],
        'Salamanca': ['Salamanca'],
        'Segovia': ['Segovia'],
        'Soria': ['Soria'],
        'Valladolid': ['Laguna de Duero', 'Medina del Campo', 'Valladolid'],
        'Zamora': ['Zamora'],
        'Ávila': ['Ávila'],
    },
    'Castilla-La Mancha': {
        'Albacete': ['Albacete', 'Hellín'],
        'Ciudad Real': ['Ciudad Real', 'Puertollano', 'Tomelloso'],
        'Cuenca': ['Cuenca'],
        'Guadalajara': ['Azuqueca de Henares', 'Guadalajara'],
        'Toledo': ['Illescas', 'Seseña', 'Talavera de la Reina', 'Toledo'],
    },
    'Cataluña': {
        'Barcelona': ['Badalona', 'Barcelona', 'Castelldefels', 'Cornellà de Llobregat', 'Granollers', "L'Hospitalet de Llobregat", 'Mataró', 'Sabadell', 'Sant Cugat del Vallès', 'Sitges', 'Terrassa'],
        'Girona': ['Blanes', 'Figueres', 'Girona', 'Lloret de Mar'],
        'Lleida': ['Lleida', 'Tàrrega'],
        'Tarragona': ['Cambrils', 'Reus', 'Salou', 'Tarragona', 'Tortosa'],
    },
    'Ceuta': {
        'Ceuta': ['Ceuta'],
    },
    'Comunidad Foral de Navarra': {
        'Navarra': ['Barañáin', 'Pamplona / Iruña', 'Tudela'],
    },
    'Comunidad de Madrid': {
        'Madrid': ['Alcalá de Henares', 'Alcobendas', 'Alcorcón', 'Boadilla del Monte', 'Fuenlabrada', 'Getafe', 'Las Rozas de Madrid', 'Leganés', 'Madrid', 'Majadahonda', 'Móstoles', 'Parla', 'Pozuelo de Alarcón', 'Rivas-Vaciamadrid', 'San Sebastián de los Reyes', 'Torrejón de Ardoz'],
    },
    'Comunitat Valenciana': {
        'Alicante': ['Alcoy / Alcoi', 'Alicante / Alacant', 'Altea', 'Benidorm', 'Calpe / Calp', 'Crevillent', 'Dénia', 'Elche / Elx', 'Elda', 'Jávea / Xàbia', 'Orihuela', 'San Vicente del Raspeig', 'Santa Pola', 'Torrevieja', 'Villajoyosa'],
        'Castellón': ['Benicàssim', 'Castellón de la Plana', 'Peñíscola', 'Vila-real', 'Vinaròs'],
        'Valencia': ['Alzira', 'Burjassot', 'Cullera', 'Gandía', 'Mislata', 'Paterna', 'Sagunto', 'Torrent', 'Valencia', 'Xirivella'],
    },
    'Extremadura': {
        'Badajoz': ['Badajoz', 'Don Benito', 'Mérida'],
        'Cáceres': ['Cáceres', 'Plasencia'],
    },
    'Galicia': {
        'A Coruña': ['A Coruña', 'Ferrol', 'Santiago de Compostela'],
        'Lugo': ['Lugo'],
        'Ourense': ['Ourense'],
        'Pontevedra': ['Pontevedra', 'Sanxenxo', 'Vigo'],
    },
    'Illes Balears': {
        'Illes Balears': ['Calvià', 'Ciutadella', 'Ibiza / Eivissa', 'Mahón / Maó', 'Manacor', 'Palma de Mallorca', 'Santa Eulària des Riu'],
    },
    'La Rioja': {
        'La Rioja': ['Calahorra', 'Logroño'],
    },
    'Melilla': {
        'Melilla': ['Melilla'],
    },
    'País Vasco': {
        'Bizkaia': ['Barakaldo', 'Bilbao', 'Getxo', 'Portugalete'],
        'Gipuzkoa': ['Eibar', 'Irun', 'San Sebastián / Donostia', 'Zarautz'],
        'Álava': ['Vitoria-Gasteiz'],
    },
    'Principado de Asturias': {
        'Asturias': ['Avilés', 'Gijón', 'Llanes', 'Oviedo'],
    },
    'Región de Murcia': {
        'Murcia': ['Cartagena', 'Lorca', 'Molina de Segura', 'Murcia', 'San Javier', 'Águilas'],
    },
}

DEFAULT_COMMUNITY = "Comunitat Valenciana"
DEFAULT_PROVINCE = "Valencia"
DEFAULT_CITY = "Valencia"


def communities() -> list[str]:
    return sorted(LOCATIONS)


def provinces(community: str) -> list[str]:
    return sorted(LOCATIONS.get(community, {}))


def cities(community: str, province: str) -> list[str]:
    return sorted(LOCATIONS.get(community, {}).get(province, []))
