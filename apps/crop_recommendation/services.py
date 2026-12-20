from .ml.predictor import predict_crop
from apps.dashboard.language import canonical
GUIDANCE={'Rice':'Suitable only where standing water and local varieties are appropriate.','Potato':'Use certified seed and monitor moisture consistently.','Millet':'Consider drought-tolerant local varieties and market access.','Maize':'Split nutrient application based on a soil test.','Pigeon pea':'Use locally recommended varieties and pest monitoring.'}
TNAU = 'https://agritech.tnau.ac.in/'
NUTRITION = {
    'rice': (
        'For transplanted lowland rice, check phosphorus needs before planting. Plan split nitrogen and potassium applications around crop stages. A leaf colour chart can help assess nitrogen demand.',
        TNAU + 'agriculture/agri_cropproduction_cereals_rice_tranpudlow_mainfield_nutrient_mgmt_inorganic.html'),
    'sugarcane': (
        'Review phosphorus needs at planting. Plan split nitrogen and potassium applications during growth. Confirm whether this is a new planting or a ratoon before choosing rates.',
        TNAU + 'expert_system/sugar/nutrientmanagement.html'),
    'wheat': (
        'Review phosphorus and potassium before sowing. Discuss splitting nitrogen between sowing and crown root initiation.',
        TNAU + 'agriculture/agri_nutrientmgt_wheat.html'),
    'maize': (
        'Use a soil-test-based NPK plan for the hybrid and irrigation system. Account for manure already incorporated before planting.',
        TNAU + 'agriculture/agri_maize_irrigated_maize.html'),
    'millet': (
        'For pearl millet, review phosphorus and potassium at sowing and split nitrogen during early growth. Confirm the millet species first.',
        TNAU + 'agriculture/agri_cropproduction_millets_cumbu.html'),
    'cotton': (
        'For irrigated cotton, select a soil-test schedule for the variety or hybrid. Review the basal nutrient mix before preparing ridges.',
        TNAU + 'agriculture/agri_cotton_Inorganic_manures%20.html'),
    'potato': (
        'Review the NPK requirement at planting and again before the first top dressing. Include any manure in the nutrient budget.',
        TNAU + 'horticulture/FERTILIZER%20SCHEDULE%20FOR%20VEGETABLES.pdf#page=4'),
    'tomato': (
        'For drip-fed hybrids, review basal phosphorus and the remaining nutrients supplied through fertigation at each growth stage.',
        TNAU + 'horticulture/ferti_schedule.pdf#page=1'),
    'pulses': (
        'Identify the pulse species before selecting fertilizer. For rice-fallow black gram, discuss suitable Rhizobium inoculation with an extension officer.',
        TNAU + 'agriculture/CropProduction/Pulses/BlackgramRiceFallow.html'),
    'barley': (
        'Confirm whether the crop is for malt or feed before planning nitrogen. Check soil phosphorus and potassium and use local rate guidance.',
        'https://extension.umn.edu/agriculture/crop-production/nutrient-management-for-minnesota-crops/fertilizing-barley'),
}


def fertility_plan(crop, ratings=None):
    key = canonical(crop).lower().replace(' ', '')
    key = {'paddy': 'rice', 'corn': 'maize', 'pearlmillet': 'millet'}.get(key, key)
    advice, url = NUTRITION.get(key, (
        'Ask a local extension officer to match nitrogen, phosphorus and potassium inputs to your crop and soil test.',
        'https://soilhealth.dac.gov.in/files/FAQ_Final_English.pdf'))
    actions = []
    for nutrient, status in (ratings or {}).items():
        if status == 'low':
            actions.append(f'{nutrient.title()} rated low. Ask about a suitable {nutrient} source and timing.')
        elif status == 'high':
            actions.append(f'{nutrient.title()} rated high. Review existing inputs before adding more.')
    return dict(crop=crop, advice=advice, url=url, actions=actions)


def recommend(features):
    result = predict_crop(features)
    result['guidance'] = GUIDANCE.get(result['crop'], 'Consult local extension services for variety and timing guidance.')
    if result['source'] != 'unavailable':
        result['plan'] = fertility_plan(result['crop'])
    return result
