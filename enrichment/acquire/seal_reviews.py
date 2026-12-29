"""Event-specific CDLI seal comparisons. See glyptic.md for the source checks."""

# Each tuple records the current event and the earlier CDLI RDF impression.
# Check all endpoints and the symbol. A composite can have other carriers
# whose inscriptions support the current assignment.
UR_LAMMA = {
    'P203235': (733058, 112615), 'P203339': (733059, 112821),
    'P203482': (733060, 113107), 'P203492': (733061, 113127),
    'P203700': (733062, 113540), 'P203975': (733063, 114084),
    'P203994': (733064, 114122), 'P381261': (733065, 434328),
    'P381285': (733066, 434376), 'P381322': (733067, 434450),
    'P381655': (733068, 435116),
}


def seal_conflict(carrier, seal, symbol, event):
    """Keep the received event and the grounds for doubting its identification."""
    claim = (carrier, seal, symbol, event)
    review = dict(kind='cdli_seal_assignment_conflict', carrier=carrier, seal=seal,
                  symbol=symbol, link_id=event, status='candidate')
    if carrier in UR_LAMMA and (seal, symbol, event) == ('P458868', 'S006158', UR_LAMMA[carrier][0]):
        old = UR_LAMMA[carrier][1]
        review.update(historical_seal='P458429', historical_symbol='S005719',
                      historical_event=f'https://cdli.network/entity/{carrier}#impression/{old}',
                      detail='The ePSD2 carrier legend names Ur-Lamma. The registered P458868 '
                             'names Ur-Šulpae, son of Lani. The earlier CDLI catalogue and RDF '
                             'record a different assignment.')
    elif claim == ('P204506', 'P455746', 'S003036', 726763):
        review.update(historical_seal='P456482', historical_symbol='S003772',
                      detail='The registered carrier and ePSD2 read ma-an-šum₂-na, as in '
                             'P456482. The registered P455746 reads lu₂-uš-gi-na.')
    elif claim == ('P207675', 'P457725', 'S005015', 726755):
        review.update(historical_seal='P525370', historical_symbol='S014351',
                      detail='The registered carrier, CDLI genre note and ePSD2 name Ur-Baba, '
                             'as in P525370. The registered P457725 names Ur-Lamma.')
    elif claim == ('P318768', 'P458878', 'S006168', 319275):
        review.update(etcsri='Q004342', etcsri_seal='P478011', etcsri_symbol='S005078',
                      detail='The carrier and P458878 read ša₃-tam. ETCSRI lists the carrier '
                             'under Q004342, linked to P478011. The CDLI genre note and '
                             'P478011 give di-ku₅. Firth discusses both readings on P478011.')
    else:
        return
    review['edition'] = 'https://oracc.museum.upenn.edu/epsd2/admin/ur3/' + carrier
    return review
