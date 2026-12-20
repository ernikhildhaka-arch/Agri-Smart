"""Offline state resolution. Never send a farmer's location to a third party."""
import gzip
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

# Postal state code, name, Hindi name, common alternate spellings and major cities.
REGIONS = {
    '01': ('Andaman and Nicobar Islands', 'अंडमान और निकोबार द्वीपसमूह', 'Andaman|Port Blair|Sri Vijaya Puram|पोर्ट ब्लेयर'),
    '02': ('Andhra Pradesh', 'आंध्र प्रदेश', 'AP|Vijayawada|Vizag|Visakhapatnam|Guntur|Amaravati|विजयवाड़ा'),
    '03': ('Assam', 'असम', 'Guwahati|Dispur|गुवाहाटी'),
    '05': ('Chandigarh', 'चंडीगढ़', 'चंडीगढ़'),
    '07': ('Delhi', 'दिल्ली', 'New Delhi|NCT of Delhi|नई दिल्ली'),
    '09': ('Gujarat', 'गुजरात', 'Ahmedabad|Vadodara|Baroda|Rajkot|Surat|Gandhinagar|अहमदाबाद|सूरत|वडोदरा'),
    '10': ('Haryana', 'हरियाणा', 'Gurgaon|Gurugram|Faridabad|Hisar|Karnal|Ambala|Panipat|Sonipat|Sonepat|Kurukshetra|Rohtak|Yamunanagar|हिसार|करनाल|पानीपत|गुरुग्राम|गुड़गाँव|अंबाला|सोनीपत|रोहतक|कुरुक्षेत्र'),
    '11': ('Himachal Pradesh', 'हिमाचल प्रदेश', 'HP|Shimla|Dharamshala|शिमला|कांगड़ा'),
    '12': ('Jammu and Kashmir', 'जम्मू और कश्मीर', 'J&K|Jammu|Srinagar|जम्मू कश्मीर|श्रीनगर|जम्मू'),
    '13': ('Kerala', 'केरल', 'Kochi|Cochin|Trivandrum|Thiruvananthapuram|कोच्चि|तिरुवनंतपुरम'),
    '14': ('Lakshadweep', 'लक्षद्वीप', 'Kavaratti|कवरत्ती'),
    '16': ('Maharashtra', 'महाराष्ट्र', 'Mumbai|Bombay|Pune|Nagpur|Nasik|Nashik|Thane|Chhatrapati Sambhajinagar|Ahilyanagar|मुंबई|मुम्बई|पुणे|नागपुर|नाशिक|सोलापुर'),
    '17': ('Manipur', 'मणिपुर', 'Imphal|इंफाल'),
    '18': ('Meghalaya', 'मेघालय', 'Shillong|शिलांग'),
    '19': ('Karnataka', 'कर्नाटक', 'Bangalore|Bengaluru|Mysore|Mysuru|Mangaluru|Mangalore|Hubballi|Hubli|बेंगलुरु|बंगलौर|मैसूर'),
    '20': ('Nagaland', 'नागालैंड', 'Kohima|Dimapur|कोहिमा'),
    '21': ('Odisha', 'ओडिशा', 'Orissa|Bhubaneswar|Cuttack|भुवनेश्वर|उड़ीसा'),
    '22': ('Puducherry', 'पुदुच्चेरी', 'Pondicherry|पांडिचेरी'),
    '23': ('Punjab', 'पंजाब', 'PB|Ludhiana|Amritsar|Mohali|Bathinda|Patiala|Jalandhar|लुधियाना|अमृतसर|मोहाली|पटियाला|बठिंडा|जालंधर'),
    '24': ('Rajasthan', 'राजस्थान', 'Jaipur|Jodhpur|Kota|Udaipur|Ajmer|जयपुर|जोधपुर|कोटा|उदयपुर|अजमेर|बीकानेर'),
    '25': ('Tamil Nadu', 'तमिलनाडु', 'TN|Chennai|Madras|Madurai|Coimbatore|चेन्नई|मदुरै'),
    '26': ('Tripura', 'त्रिपुरा', 'Agartala|अगरतला'),
    '28': ('West Bengal', 'पश्चिम बंगाल', 'WB|Kolkata|Calcutta|Howrah|कोलकाता'),
    '29': ('Sikkim', 'सिक्किम', 'Gangtok|गंगटोक'),
    '30': ('Arunachal Pradesh', 'अरुणाचल प्रदेश', 'Itanagar|ईटानगर'),
    '31': ('Mizoram', 'मिज़ोरम', 'Aizawl|आइजोल|मिजोरम'),
    '33': ('Goa', 'गोवा', 'Panaji|Panjim|पणजी'),
    '34': ('Bihar', 'बिहार', 'Patna|Muzaffarpur|Gaya|Bhagalpur|पटना|गया|मुजफ्फरपुर|भागलपुर'),
    '35': ('Madhya Pradesh', 'मध्य प्रदेश', 'MP|Bhopal|Indore|Jabalpur|Gwalior|Ujjain|भोपाल|इंदौर|जबलपुर|ग्वालियर|उज्जैन'),
    '36': ('Uttar Pradesh', 'उत्तर प्रदेश', 'UP|Lucknow|Noida|Greater Noida|Ghaziabad|Kanpur|Varanasi|Banaras|Prayagraj|Allahabad|Agra|Gorakhpur|Bareilly|Meerut|Muzaffarnagar|Ayodhya|लखनऊ|कानपुर|नोएडा|आगरा|मेरठ|गोरखपुर|वाराणसी|प्रयागराज|गाज़ियाबाद|सहारनपुर|बरेली|मुजफ्फरनगर|बिजनौर'),
    '37': ('Chhattisgarh', 'छत्तीसगढ़', 'Raipur|रायपुर'),
    '38': ('Jharkhand', 'झारखंड', 'Ranchi|Jamshedpur|रांची|राँची'),
    '39': ('Uttarakhand', 'उत्तराखंड', 'Uttaranchal|Dehradun|Haridwar|Roorkee|देहरादून|हरिद्वार|रुड़की'),
    '40': ('Telangana', 'तेलंगाना', 'Hyderabad|Warangal|हैदराबाद|वारंगल'),
    '41': ('Ladakh', 'लद्दाख', 'Leh|Kargil|लेह|कारगिल'),
    '52': ('Dadra and Nagar Haveli and Daman and Diu', 'दादरा और नगर हवेली और दमन और दीव', 'Daman|Diu|Silvassa|Dadra and Nagar Haveli|Daman and Diu|दमन|दीव'),
}


def normalize(value):
    value = unicodedata.normalize('NFKC', value.casefold()).replace('&', 'and')
    return re.sub(r'[\s.,_()/-]+', '', value)


ALIASES = {normalize(alias): code for code, (name, hi, cities) in REGIONS.items()
           for alias in [name, hi, *cities.split('|')]}


@lru_cache(maxsize=1)
def index():
    with gzip.open(Path(__file__).with_name('places.json.gz'), 'rt', encoding='utf8') as data:
        return json.load(data)


def resolve(place):
    if ',' in place:
        # A state supplied after the city disambiguates shared town names.
        suffix = normalize(place.rsplit(',', 1)[1])
        if suffix in ALIASES:
            return [ALIASES[suffix]]
    key = normalize(place)
    if key in ('aurangabad', 'औरंगाबाद'):
        return ['16', '34']
    if key in ('bilaspur', 'बिलासपुर'):
        return ['11', '37']
    if not key:
        return []
    if key in ALIASES:
        return [ALIASES[key]]
    if key.isdecimal():
        key = ''.join(str(unicodedata.decimal(c)) for c in key)
    return index().get(key, [])
