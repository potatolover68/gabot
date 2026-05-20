'''
Copyright (c) 2022 Mike Christie
Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies
of the Software, and to permit persons to whom the Software is furnished to do
so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
'''

import urllib.parse
import re
import datetime
import time
import pywikibot
pywikibot.config.max_retries=2
# Cache the enwiki Site object so we don't recreate it for every nomination.
_ENWIKI_SITE = None
def get_enwiki_site():
    global _ENWIKI_SITE
    if _ENWIKI_SITE is None:
        _ENWIKI_SITE = pywikibot.Site('en', 'wikipedia')
    return _ENWIKI_SITE
from pywikibot import pagegenerators
import pymysql
import operator
import GA_config
import sys
#from dateutil.parser import parse
from dateutil import parser
import mwparserfromhell
from mwparserfromhell.nodes import Template, Text, Comment
from collections import defaultdict
from Messages import MessageKind, MessageScope, BotMessage, report_message

SAVES_ATTEMPTED = 0
SAVES_SUCCEEDED = 0
SAVES_FAILED = 0

def inc_save_attempted():
    global SAVES_ATTEMPTED
    SAVES_ATTEMPTED += 1

def inc_save_succeeded():
    global SAVES_SUCCEEDED
    SAVES_SUCCEEDED += 1

def inc_save_failed():
    global SAVES_FAILED
    SAVES_FAILED += 1

def save_page(page, summary, **kwargs):
    """
    Wrapper around page.save() that:
    - increments save counters
    - supports additional page.save() keyword args (e.g., minor=False)
    """
    inc_save_attempted()
    try:
        page.save(summary, **kwargs)
        inc_save_succeeded()
        return True
    except Exception:
        inc_save_failed()
        raise

def save_page_report_operational(conn, page, summary, source, title, failure_message, **kwargs):
    """
    Save a wiki page using save_page(); if the save fails, report it as an
    operational issue and return False instead of raising.

    This is for ordinary wiki writes that should surface on the operational
    status page when MediaWiki / API / save problems occur.

    Do not use this for writing the reporting surfaces themselves
    (operational status page, GAN errors page, bug page), because those need
    non-recursive failure handling.
    """
    try:
        save_page(page, summary, **kwargs)
        return True
    except Exception as e:
        GAN.report_operational_issue(
            conn,
            source,
            title,
            f"{failure_message}: {type(e).__name__}: {e}",
        )
        return False

class Topic:

    @classmethod
    def initialize(cls):
        topics = {}
        subtopics = {}
        
        topic = Topic("Agriculture, food and drink")
        subtopic = Subtopic("Agriculture, food and drink", topic, ["FARM","FOOD"], 'This includes agriculture and farming, horticulture and forestry, restaurants, cuisines, food, drink, food and drink companies, food and drink people, and cookery books.', 'Tango icon nature.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Art and architecture")
        subtopic = Subtopic("Art and architecture", topic, ["ART","ARCH"], 'This includes art, architecture, religious architecture, artists, architects, museums, and galleries.','Nuvola apps package graphics.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Engineering and technology")
        subtopic = Subtopic("Computing and engineering", topic, ['COMP','ENG'], 'This includes computer-related businesses and businesspeople, cryptography, engineers and inventors, engineering technology, engineering failures and disasters, hardware, standards and protocols, programming, software, websites, and the Internet.','Nuvola apps display.png')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic('Transport',topic,['TRANS'],'This includes air transport, maritime transport, rail transport, rail bridges/tunnels/stations, trains and locomotives, road infrastructure, road transportation and policy, and transport by region.','Nuvola apps ksysv.png')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Geography and places")
        subtopic = Subtopic("Geography", topic, ["GEO"], 'This includes bodies of water and water formations, geographers and explorers, human geography, islands, landforms, national and state parks, nature reserves, conservation areas, countryside routes, and urban/historical sites. Note: This does not include urban public parks, which are added to the Recreation subtopic.', 'Gnome-globe.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Places", topic, ["PLACE"], 'This includes countries, states, counties, cities, neighborhoods, and other political designations in Africa, Antarctica, Asia, Australia and the Pacific, Europe, Middle East, North America, and South America.', 'P countries-vector.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("History")
        subtopic = Subtopic("Royalty, nobility and heraldry", topic, ["ROYAL"], 'This includes flags and heraldry, historical monarchs, royalty, and nobility.', 'Azure-Cross-Or-Heraldry.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("World history", topic, ["HIST"], 'This includes archaeology and archaeologists, historians and chroniclers, history books, historical heads of state and government, historical politicians, historical figures, African history, North American history, South American history, Asian history, Australian and Oceania history, European history, Middle Eastern history, and global history. Note: This does not include historical royalty or nobility, who are added to the Royalty, nobility and heraldry subtopic.', 'Greek deity head icon.png')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Language and literature")
        subtopic = Subtopic("Language and literature", topic, ["LANG","LIT"], "This includes alphabets and transliteration, ancient texts, biographies, autobiographies, essays, diaries, and travelogues, characters and fictional items, children's stories, fairy tales, and nursery rhymes, comics, literary genres, literary theory, languages, nonfiction, novels, plays, poetry, short fiction/anthologies, words and linguistics, writers, publishers, and critics.", 'Nuvola apps fonts.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Mathematics")
        subtopic = Subtopic("Mathematics and mathematicians", topic, ["MATH","MATHS"], 'This includes mathematics, mathematical problems, and mathematicians.', 'Nuvola apps edu mathematics-p.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Media and drama")
        subtopic = Subtopic("Film", topic, ["FILM"], 'This includes film overview articles, film franchises, and film titles. Note: Articles on films that have not yet been released are not eligible to be nominated, as details within the article will change after release.', 'Film reel.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Media and drama", topic, ["STAGE"], 'This includes people in the media (including actors, directors, models, performers, and celebrities), fictional characters and technologies, animation, cinema, radio, theatre, musical theatre, dance, and opera.', 'Drama-icon.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Television", topic, ["TV"], 'This includes television overview articles, television networks, television series, television episodes and specials, and television characters.', 'TV-icon-2.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Music")
        subtopic = Subtopic("Albums", topic, ["ALBUM"], 'This includes record albums, soundtracks, and video albums.', 'CD icon test.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Songs", topic, ["SONG"], 'This includes songs from any era.', 'Song icon.png')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Other music articles", topic, ["MUS"], 'This includes music awards, music by nation/people/region/country, music genres, music styles, music eras, musical theory, musical instruments, music techniques, music businesses and events, music compositions, performers, groups, composers, and other music people.', 'Saxophone-icon.svg')
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Natural sciences")
        subtopic = Subtopic("Biology and medicine", topic, ["BIO","MED"], "This includes biology (including biologists, biology books, and evolution/reproduction), medicine (including medicine books, diseases/medical conditions, history of medicine, medical people/institutions, and medical procedures), pharmacology (including vaccines and drug classes), viruses, and organisms (including bacterial species, protists, fungi, plants, and animals such as mammals, birds, dinosaurs, reptiles/amphibians, fish, arthropods, other invertebrates, and domestic animals).","DNA icon.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Chemistry and materials science", topic, ["CHEM","MATSCI"], "This includes chemistry theory, chemistry books, types of chemical analyses, types of chemical transformations, named reactions, chemical compounds and materials, chemical substructures and groups, elements, chemistry and materials science organizations, and chemists/materials scientists.", "Nuvola apps edu science.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Earth sciences", topic, ["EARTH","CLIMATE","WEATHER"], "This includes geology (including geologists, geophysics and geophysicists, mineralogy and mineralogists, and earthquakes) and meteorology (meteorological observatories, storm sciences, tropical cyclones, tropical cyclone seasons, storm effects, weather, and winter storms), oceanography and climate sciences (current climate change and paleoclimate).", "Jordens inre.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Physics and astronomy", topic, ["PHYS","ASTRO"], "This includes physics and physicists, astronomy and astronomers, astrophysics and astrophysicists, the solar system, constellations and asterisms, stars, galaxies, extrasolar objects, and rocketry/spaceflight.", "Nuvola apps katomic.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Philosophy and religion")
        subtopic = Subtopic("Philosophy and religion", topic, ["PHIL","REL"], "This includes divinities and protohistoric figures, myths, mythology, and miracles, philosophies and philosophers, philosophical movements, philosophical doctrines/teachings/texts/symbols, religions and religious figures, religious movements, religious congregations and organizations, religious doctrines/teachings/texts/symbols. Note: This does not include religious buildings, which are added to the Art and architecture subtopic.", "Yin yang.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Social sciences and society")
        subtopic = Subtopic("Culture, sociology and psychology", topic, ["CULTURE","SOC","SOCIO","PSYCH"], "This includes culture and cultural studies, cultural symbols, Internet culture, cultural organizations and events, ethnic groups, psychology and psychologists, anthropology and anthropologists, sociology and sociologists, and globalization.", "Nuvola apps kuser.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Education", topic, ["EDU"], "This includes education, educators, and educational institutions.", "Nuvola apps edu miscellaneous.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Economics and business", topic, ["ECON","BUS"], "This includes advertising and marketing, businesspeople, businesses and organizations, economics, and numismatics/currencies.", "Nuvola mimetypes kchart chrt.png")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Law", topic, ["LAW"], "This includes law cases, domestic law, constitutional law, international law, crime, criminals, punishment, victims, ethics, lawyers, judges/legal academics, and legal institutions/buildings.", "Icon-Rechtshinweis-blau2-Asio.png")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Magazines and print journalism", topic, ["MEDIA","PRINT"], "This includes journalism and journalists, newspapers, magazines, and journals.", "Canon EOS Rebel.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Politics and government", topic, ["POL","GOVT"], "This includes heads of state and government, intelligence and espionage, international organizations, political and governmental institutions, political districts, political direction and governance, political events and elections, political figures, political issues, political theory and analysis, and political parties/movements.  Note: This does not include deceased politicians or former heads of state and government, who are added to the World history subtopic.", "Vote.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Sports and recreation")
        subtopic = Subtopic("Football", topic, ["FOOTBALL"], "This includes association football (soccer), Australian rules football, Gaelic football, gridiron football (including American football, arena football, and Canadian football), international rules football, rugby league, rugby union, and historical forms of football.", "Soccerball.jpg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Other sports", topic, ["SPORT"], "This includes all sports other than football, including baseball (including baseball teams/events and baseball people), basketball (basketball teams/events and basketball people), cricket (including cricket teams/events and people), hockey (field and ice hockey teams/events/arenas and hockey people), pro wrestling (events, people, and organizations), cue sports (billiards, pool, snooker, and other cue sports), and other sports (including curling, cycling, equestrianism, golf, lacrosse, mixed martial arts/boxing, Motorsport, Olympics and Paralympics, rowing, running, track and field, skating, skiing, swimming/water sports, tennis, chess, sports mascots/supporters, and sports miscellanea).", "Baseball.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic
        subtopic = Subtopic("Recreation", topic, ["REC"], "This includes board/card/role-playing games, poker, toys, zoos, public parks, and amusements.", "Playing card heart 3.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Video games")
        subtopic = Subtopic("Video games", topic, ["VG"], "This includes early video games, video game titles, video game series, video game characters, video game genres, video game systems/services, video game history and development, the video game industry, video game developers, video game terms, and game elements.", "WPVG icon 2016.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Warfare")
        subtopic = Subtopic("Warfare", topic, ["WAR"], "This includes armies and military units, battles, exercises, and conflicts (from ancient history through the present), massacres, war crimes, and legal issues of warfare, military aircraft, military awards and decorations, military museums and memorials, military people, warships and naval units (including ship types, naval technology, and warships by country) weapons, equipment, and buildings (including military programs, uniforms, installations, and castles).", "Miecze.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        topic = Topic("Miscellaneous")
        subtopic = Subtopic("Miscellaneous", topic, ["MISC"], "This includes anything that does not fit into one of the topics above.", "Symbol dot dot dot gray.svg")
        topic.add_subtopic(subtopic)
        topics[topic.name] = topic
        subtopics[subtopic.name] = subtopic

        return [topics, subtopics]

    def __init__(self, name):
        self.name = name
        self.subtopics = []

    def add_subtopic(self, subtopic):
        self.subtopics.append(subtopic)

    def header(self, target):
        header = ""
        if target == 'Wikipedia':
            header = "==" + self.name + "==\n"
        return header

class Subtopic:

    # A dictionary to look up what subtopic corresponds to an abbreviated form.
    # Note that the subtopic name itself has to be in this dictionary -- e.g.  subtopic_var_dict['agriculture, food and drink']='Agriculture, food and drink'
    # is necessary.  This is because the nom __init__ checks for this.  That may be removable but for now it's easier to leave it as is.

    subtopic_var_dict = {}
    subtopic_var_dict['agriculture, food and drink']='Agriculture, food and drink'
    subtopic_var_dict['agriculture']='Agriculture, food and drink'
    subtopic_var_dict['cuisine']='Agriculture, food and drink'
    subtopic_var_dict['cuisines']='Agriculture, food and drink'
    subtopic_var_dict['cultivation']='Agriculture, food and drink'
    subtopic_var_dict['drink']='Agriculture, food and drink'
    subtopic_var_dict['farming and cultivation']='Agriculture, food and drink'
    subtopic_var_dict['farming']='Agriculture, food and drink'
    subtopic_var_dict['food and drink']='Agriculture, food and drink'
    subtopic_var_dict['food']='Agriculture, food and drink'
    subtopic_var_dict['architecture']='Art and architecture'
    subtopic_var_dict['art']='Art and architecture'
    subtopic_var_dict['art and architecture']='Art and architecture'
    subtopic_var_dict['arts']='Art and architecture'
    subtopic_var_dict['applied sciences']='Computing and engineering'
    subtopic_var_dict['applied sciences and technology']='Computing and engineering'
    subtopic_var_dict['computers']='Computing and engineering'
    subtopic_var_dict['computing']='Computing and engineering'
    subtopic_var_dict['computing and engineering']='Computing and engineering'
    subtopic_var_dict['eng']='Computing and engineering'
    subtopic_var_dict['engineering']='Computing and engineering'
    subtopic_var_dict['engineering and technology']='Computing and engineering'
    subtopic_var_dict['engineering, applied sciences and technology']='Computing and engineering'
    subtopic_var_dict['engineering, applied, sciences and technology']='Computing and engineering'
    subtopic_var_dict['engtech']='Computing and engineering'
    subtopic_var_dict['technology']='Computing and engineering'
    subtopic_var_dict['transport']='Transport'
    subtopic_var_dict['geography and places']='Geography'
    subtopic_var_dict['geography']='Geography'
    subtopic_var_dict['places']='Places'
    subtopic_var_dict['heraldry']='Royalty, nobility and heraldry'
    subtopic_var_dict['nobility']='Royalty, nobility and heraldry'
    subtopic_var_dict['royalty']='Royalty, nobility and heraldry'
    subtopic_var_dict['royalty, nobility and heraldry']='Royalty, nobility and heraldry'
    subtopic_var_dict['royalty, nobility, and heraldry']='Royalty, nobility and heraldry'
    subtopic_var_dict['archaeology']='World history'
    subtopic_var_dict['history']='World history'
    subtopic_var_dict['world history']='World history'
    subtopic_var_dict['langling']='Language and literature'
    subtopic_var_dict['langlit']='Language and literature'
    subtopic_var_dict['language']='Language and literature'
    subtopic_var_dict['language and literature']='Language and literature'
    subtopic_var_dict['languages']='Language and literature'
    subtopic_var_dict['languages and linguistics']='Language and literature'
    subtopic_var_dict['languages and literature']='Language and literature'
    subtopic_var_dict['ling']='Language and literature'
    subtopic_var_dict['linguistics']='Language and literature'
    subtopic_var_dict['lit']='Language and literature'
    subtopic_var_dict['literature']='Language and literature'
    subtopic_var_dict['math']='Mathematics and mathematicians'
    subtopic_var_dict['mathematics']='Mathematics and mathematicians'
    subtopic_var_dict['mathematics and mathematicians']='Mathematics and mathematicians'
    subtopic_var_dict['maths']='Mathematics and mathematicians'
    subtopic_var_dict['film']='Film'
    subtopic_var_dict['films']='Film'
    subtopic_var_dict['movie']='Film'
    subtopic_var_dict['movies']='Film'
    subtopic_var_dict['ballet']='Media and drama'
    subtopic_var_dict['dance']='Media and drama'
    subtopic_var_dict['drama']='Media and drama'
    subtopic_var_dict['media']='Media and drama'
    subtopic_var_dict['media and drama']='Media and drama'
    subtopic_var_dict['opera']='Media and drama'
    subtopic_var_dict['other theatre, film and drama']='Media and drama'
    subtopic_var_dict['other theatre, film and drama articles']='Media and drama'
    subtopic_var_dict['other theatre, film, and drama']='Media and drama'
    subtopic_var_dict['other theatre, film, and drama articles']='Media and drama'
    subtopic_var_dict['theater']='Media and drama'
    subtopic_var_dict['theatre']='Media and drama'
    subtopic_var_dict['theatre, film and drama']='Media and drama'
    subtopic_var_dict['theatre, film and drama articles']='Media and drama'
    subtopic_var_dict['theatre, film, and drama']='Media and drama'
    subtopic_var_dict['theatre, film, and drama articles']='Media and drama'
    subtopic_var_dict['episode']='Television'
    subtopic_var_dict['episodes']='Television'
    subtopic_var_dict['television']='Television'
    subtopic_var_dict['tv']='Television'
    subtopic_var_dict['music']='Other music articles'
    subtopic_var_dict['classical compositions']='Other music articles'
    subtopic_var_dict['other music articles']='Other music articles'
    subtopic_var_dict['albums']='Albums'
    subtopic_var_dict['songs']='Songs'
    subtopic_var_dict['natural sciences']='Physics and astronomy'
    subtopic_var_dict['natsci']='Physics and astronomy'
    subtopic_var_dict['astronomy']='Physics and astronomy'
    subtopic_var_dict['astrophysics']='Physics and astronomy'
    subtopic_var_dict['cosmology']='Physics and astronomy'
    subtopic_var_dict['natural science']='Physics and astronomy'
    subtopic_var_dict['natural sciences']='Physics and astronomy'
    subtopic_var_dict['physics and astronomy']='Physics and astronomy'
    subtopic_var_dict['physics']='Physics and astronomy'
    subtopic_var_dict['biology and medicine']='Biology and medicine'
    subtopic_var_dict['biology']='Biology and medicine'
    subtopic_var_dict['medicine']='Biology and medicine'
    subtopic_var_dict['chemistry and materials science']='Chemistry and materials science'
    subtopic_var_dict['chemistry']='Chemistry and materials science'
    subtopic_var_dict['atmospheric science']='Earth sciences'
    subtopic_var_dict['earth science']='Earth sciences'
    subtopic_var_dict['earth sciences']='Earth sciences'
    subtopic_var_dict['geology']='Earth sciences'
    subtopic_var_dict['geophysics']='Earth sciences'
    subtopic_var_dict['meteorology and atmospheric science']='Earth sciences'
    subtopic_var_dict['mineralogy']='Earth sciences'
    subtopic_var_dict['meteorology']='Earth sciences'
    subtopic_var_dict['philosophy and religion']='Philosophy and religion'
    subtopic_var_dict['philrelig']='Philosophy and religion'
    subtopic_var_dict['mysticism']='Philosophy and religion'
    subtopic_var_dict['myth']='Philosophy and religion'
    subtopic_var_dict['mythology']='Philosophy and religion'
    subtopic_var_dict['phil']='Philosophy and religion'
    subtopic_var_dict['philosophy']='Philosophy and religion'
    subtopic_var_dict['relig']='Philosophy and religion'
    subtopic_var_dict['religion']='Philosophy and religion'
    subtopic_var_dict['religion, mysticism and mythology']='Philosophy and religion'
    subtopic_var_dict['culture, sociology and psychology']='Culture, sociology and psychology'
    subtopic_var_dict['culture, society and psychology']='Culture, sociology and psychology'
    subtopic_var_dict['culture, sociology, and psychology']='Culture, sociology and psychology'
    subtopic_var_dict['culture, society, and psychology']='Culture, sociology and psychology'
    subtopic_var_dict['social sciences and society']='Culture, sociology and psychology'
    subtopic_var_dict['socsci']='Culture, sociology and psychology'
    subtopic_var_dict['culture and society']='Culture, sociology and psychology'
    subtopic_var_dict['culture']='Culture, sociology and psychology'
    subtopic_var_dict['psychology']='Culture, sociology and psychology'
    subtopic_var_dict['social science']='Culture, sociology and psychology'
    subtopic_var_dict['social sciences']='Culture, sociology and psychology'
    subtopic_var_dict['society']='Culture, sociology and psychology'
    subtopic_var_dict['education']='Education'
    subtopic_var_dict['economics and business']='Economics and business'
    subtopic_var_dict['business and economics']='Economics and business'
    subtopic_var_dict['business']='Economics and business'
    subtopic_var_dict['economics']='Economics and business'
    subtopic_var_dict['law']='Law'
    subtopic_var_dict['journalism and media']='Magazines and print journalism'
    subtopic_var_dict['journalism']='Magazines and print journalism'
    subtopic_var_dict['magazines and print journalism']='Magazines and print journalism'
    subtopic_var_dict['media and journalism']='Magazines and print journalism'
    subtopic_var_dict['gov']='Politics and government'
    subtopic_var_dict['government']='Politics and government'
    subtopic_var_dict['politics and government']='Politics and government'
    subtopic_var_dict['politics']='Politics and government'
    subtopic_var_dict['sports and recreation']='Other sports'
    subtopic_var_dict['other sports']='Other sports'
    subtopic_var_dict['sports']='Other sports'
    subtopic_var_dict['everyday life']='Recreation'
    subtopic_var_dict['everydaylife']='Recreation'
    subtopic_var_dict['games']='Recreation'
    subtopic_var_dict['recreation']='Recreation'
    subtopic_var_dict['sports (other)']='Other sports'
    subtopic_var_dict['sport and recreation']='Other sports'
    subtopic_var_dict['sport']='Other sports'
    subtopic_var_dict['sports (football)']='Football'
    subtopic_var_dict['football']='Football'
    subtopic_var_dict['association football']='Football'
    subtopic_var_dict['soccer']='Football'
    subtopic_var_dict['american football']='Football'
    subtopic_var_dict['canadian football']='Football'
    subtopic_var_dict['gridiron football']='Football'
    subtopic_var_dict['gaelic football']='Football'
    subtopic_var_dict['australian football']='Football'
    subtopic_var_dict['australian rules football']='Football'
    subtopic_var_dict['rugby']='Football'
    subtopic_var_dict['rugby union']='Football'
    subtopic_var_dict['rugby league']='Football'
    subtopic_var_dict['video games']='Video games'
    subtopic_var_dict['video and computer games']='Video games'
    subtopic_var_dict['warfare']='Warfare'
    subtopic_var_dict['war']='Warfare'
    subtopic_var_dict['aircraft']='Warfare'
    subtopic_var_dict['battles and exercises']='Warfare'
    subtopic_var_dict['battles']='Warfare'
    subtopic_var_dict['decorations and memorials']='Warfare'
    subtopic_var_dict['military']='Warfare'
    subtopic_var_dict['military people']='Warfare'
    subtopic_var_dict['units']='Warfare'
    subtopic_var_dict['war and military']='Warfare'
    subtopic_var_dict['warships']='Warfare'
    subtopic_var_dict['weapons and buildings']='Warfare'
    subtopic_var_dict['weapons']='Warfare'
    subtopic_var_dict['miscellaneous']='Miscellaneous'

    def __init__(self, name, topic, anchors, intro_text, icon_file):
        self.topic = topic
        self.name = name
        self.anchors = anchors
        self.intro_text = intro_text
        self.icon_file = icon_file
        self.nom_list = {}

        self.section_header_line = "=== " + self.name + " ==="
        self.icon_line = '[[File:' + self.icon_file + '|22px|left]]'
        self.anchor_line = ''
        self.shortcut_line = ''
        if len(anchors) > 0:
            self.shortcut_line = '{{shortcut'
            for a in anchors:
                self.anchor_line += '{{anchor|' + a + '}}'
                self.shortcut_line += '|WP:GAN#' + a
            self.shortcut_line += '}}'

    def add_nom(self, nom):
        self.nom_list[nom.title] = nom

    def section_header(self):
        header_rows = [
            "",
            self.icon_line,
            self.anchor_line,
            "",
            self.section_header_line,
            self.shortcut_line,
            "",
            "::" + self.intro_text,
            ""
        ]
        return('\n'.join(header_rows))

class Nom:
    # Class variable dictionary to hold the status letter/status string relationship
    status_strings = {
                'R' : 'Under review',
                '2' : '2nd opinion',
                'H' : 'On hold',
                'P' : 'Passed',
                'F' : 'Failed',
                'X' : 'Removed',
                ''  : 'Start review'
    }

    status_template_strings = {
                'R' : 'onreview',
                '2' : '2ndopinion',
                'H' : 'onhold',
                '' : ''
    }

    @classmethod
    def canonicalize_username(cls, username):
        if not username:
            return None
        site = get_enwiki_site()
        upage = pywikibot.Page(site, "User:" + username)
        return upage.title()[5:]

    @classmethod
    def extract_user_name_from_wikitext(cls, user_text):
        """
        Try to extract a username from a string that may contain:
        [[User:Name|...]], [[User talk:Name|...]], plain 'User:Name', etc.
        Returns username (without 'User:' prefix, without subpage) or None.
        """
        if not user_text:
            return None

        m = re.search(r'(User:|User talk:|User_talk:)[^\|\]]+', user_text, flags=re.IGNORECASE)
        if not m:
            return None

        frag = user_text[m.span()[0]:m.span()[1]]
        # frag like 'User:Foo/Bar' or 'User talk:Foo' or 'User_talk:Foo'
        if ':' not in frag:
            return None

        username = frag.split(':', 1)[1].split('/', 1)[0].strip()
        return username or None

    @classmethod
    def is_a_GA(cls, page):  # returns True if the article is a GA (article or talk page)
        cats = {x.title() for x in page.categories()}
        return ('Category:Wikipedia good articles' in cats or 'Category:Good articles' in cats)

    @classmethod
    def is_an_FA(cls, page):  # returns True if the article is featured; works for both article and talk page
        cats = {x.title() for x in page.categories()}
        return ('Category:Wikipedia featured articles' in cats or 'Category:Featured articles' in cats)

    @classmethod
    def is_an_FFA(cls, page):  # returns True if the article is a former featured article; works for both article and talk page
        if page.title()[:5] == "Talk:":
            talk_page = page
        else:
            site = get_enwiki_site()
            talk_page = pywikibot.Page(site, "Talk:" + page.title())
        cats = {x.title() for x in talk_page.categories()}
        return 'Category:Wikipedia former featured articles' in cats
 
    @classmethod
    def clean_user_name(cls, user_name): # returns user_name stripped of any section anchors
        hash = user_name.find('#')
        if hash > 0:
            return user_name[:hash]
        else:
            return user_name
 
    @classmethod
    def get_article_page_id(cls, title):
        site = get_enwiki_site()
        article_page = pywikibot.Page(site, title)
        try:
            if article_page.exists():
                return article_page.pageid
        except pywikibot.exceptions.Error:
            return None
        return None

    @classmethod
    def get_title_from_article_page_id(cls, article_page_id):
        if article_page_id is None:
            return None

        site = get_enwiki_site()
        try:
            article_page = pywikibot.Page(site, pageid=int(article_page_id))
            if article_page.exists():
                return article_page.title()
        except (pywikibot.exceptions.Error, TypeError, ValueError):
            return None
        return None

    def __init__(
        self,
        conn,
        topic,
        subtopic,
        title,
        status,
        page_num,
        nominator,
        nomination_ts,
        note,
        shortdesc,
        msgs=None,
        article_page_id=None,
        populate_article_page_id=False,
        prof=None,
    ):
        
        #GAN.log(conn, "Nom:init","Called with page:",page_num)
        if subtopic.lower() not in Subtopic.subtopic_var_dict.keys():
            self.subtopic = 'Miscellaneous'
        else:
            self.subtopic = Subtopic.subtopic_var_dict[subtopic.lower()]
        self.topic = topic
        self.title = title
        self.status = status
        self.page_num = page_num
        self.nominator = nominator
        self.nomination_ts = nomination_ts
        self.note = note
        self.shortdesc = shortdesc
        self.article_page_id = article_page_id
        if self.article_page_id is None and populate_article_page_id:
            self.article_page_id = Nom.get_article_page_id(title)

        self.nominator_reviews = 0
        self.nominator_GAs = 0
        self.nominator_edit_age = 0 # time in days since nominator's last edit
        self.reviewer_reviews = 0
        self.reviewer_GAs = 0
        self.reviewer_edit_age = 0 # time in days since reviewer's last edit
        self.nom_edits = 0
        self.reviewer = None
        self.review_started_ts = None
        self.custom_sort_2 = ""
        self.edit_summary = ""
        self.status_template_string = ""

        self.warnings = []

        self.msgs = msgs or []
        self.get_review_info(conn, title, page_num, prof=prof)

        self.hold_ts = None # Time when the nomination was placed on hold
        self.second_opinion_ts = None # Time when the nomination status was changed to second opinion requested

        if status not in Nom.status_strings:  # Change an invalid status to waiting for review
            status = ''
        self.status_string = Nom.status_strings[status]
        if status not in Nom.status_template_strings:  # Change an invalid status to waiting for review
            self.status_template_string = Nom.status_template_strings['']
        else:
            self.status_template_string = Nom.status_template_strings[status]
        self.status_string = Nom.status_strings[status]

        if not self.review_page_exists and self.status not in ('X', ''):
            report_message(
                conn,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.NOMINATION,
                    short_text="Status indicates review has started but there is no review page",
                    source="Nom.__init__",
                    title=self.title,
                    page_no=self.page_num,
                    nomination_obj=self,
                    gan_error_text=(
                        "Status of [[" + self.title + "]] / " + str(self.page_num)
                        + " is " + self.status
                        + " indicating review has started but there is no review page\n"
                    ),
                ),
            )

        # Now we need to set the second opinion and hold timestamps, if they exist.  These are not shown on the review or talk pages, so we have to get them from the active_nominations table.
        if self.review_started_ts is not None:
            active_nomination = Active_nomination.get_active_nomination(conn, title)
            if active_nomination is None:
                # If we're here, this is the first time we've seen this nomination, since it's not in the active_nominations stored during the last run.
                if self.status == 'H':
                    self.hold_ts = datetime.datetime.utcnow()
                if self.status == '2':
                    self.second_opinion_ts = datetime.datetime.utcnow()
            else:
                self.hold_ts = active_nomination['hold_ts']
                self.second_opinion_ts = active_nomination['second_opinion_ts']

        age_of_nom = datetime.datetime.utcnow() - self.nomination_ts
        self.age_in_days = age_of_nom.days
        self.age_in_seconds_without_days = age_of_nom.seconds
        self.R_over_G = 0
        self.R_plus_one_over_G = 0
        self.recalculate_RG()
        self.recalculate_R_plus_one_over_G()
        self.recalculate_custom_sort()

    def has_a_pledge(self):
        if re.match(r'.*(pledge|WP:GARP).*', self.note):
            return True
        else:
            return False

    def get_review_info(self, conn, title, page_num, prof=None):

        self.review_page_name = "Talk:" + title + "/GA" + str(page_num)
        self.reviewer = None
        self.review_started_ts = None
        self.review_page_exists = False

        site = get_enwiki_site()
        review_page = pywikibot.Page(site, self.review_page_name)
        try:
            t0 = time.perf_counter()
            self.review_page_exists = review_page.exists()
            if prof is not None:
                prof.add("get_review_info_exists", time.perf_counter() - t0, title=title)
        except pywikibot.exceptions.ServerError as e:
            GAN.report_operational_issue(
                conn,
                "get_review_info:exceptions",
                title,
                f"Transient ServerError testing existence of review page {self.review_page_name}: {type(e).__name__}: {e}",
            )
            self.review_page_exists = False
        if self.review_page_exists:
            # If it exists we still need to check if it's a redirect
            try:
                t0 = time.perf_counter()
                review_page.get()
                if prof is not None:
                    prof.add("get_review_info_get", time.perf_counter() - t0, title=title)
            except pywikibot.exceptions.IsRedirectPageError as e:
                # If it's a redirect, try getting the target page instead
                review_page_redir_target = pywikibot.Page(site,e.title[2:-2])
                try:
                    if review_page_redir_target.exists():
                        review_page = review_page_redir_target
                    else:
                        # Here the review page is a redirect but it doesn't redirect to an actual page
                        self.review_page_exists = False
                except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError, pywikibot.exceptions.Error) as ex:
                    GAN.report_operational_issue(
                        conn,
                        "get_review_info:exceptions",
                        title,
                        f"Transient error testing redirect target existence for review page {self.review_page_name}: {type(ex).__name__}: {ex}",
                    )
                    self.review_page_exists = False
        if self.review_page_exists:
            try:
                t0 = time.perf_counter()
                self.reviewer = review_page.oldest_revision['user']
                self.review_started_ts = review_page.oldest_revision['timestamp']
                if prof is not None:
                    prof.add("get_review_info_oldest_revision", time.perf_counter() - t0, title=title)
            except pywikibot.exceptions.ServerError as e:
                GAN.report_operational_issue(
                    conn,
                    "get_review_info:exceptions",
                    title,
                    f"Transient ServerError retrieving oldest revision of review page {self.review_page_name}: {type(e).__name__}: {e}",
                )
                self.reviewer = None
                self.review_started_ts = None
                self.review_page_exists = False

    def update_timestamps(self, old_status):
        if self.status == 'H' and old_status in ['', '2', 'R']:
            self.hold_ts = datetime.datetime.utcnow()
        if self.status == '2' and old_status in ['', 'H', 'R']:
            self.second_opinion_ts = datetime.datetime.utcnow()

    def add_GA_star(self, conn):
        site = get_enwiki_site()
        article_page = pywikibot.Page(site, self.title)
        # May need to eventually check that this is not a redirect, and go to the target if it is.
        try:
            article_text = article_page.text
        except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError, pywikibot.exceptions.Error) as e:
            GAN.report_operational_issue(
                conn,
                "Nom.add_GA_star",
                self.title,
                f"Error reading article page while adding GA star: {type(e).__name__}: {e}",
            )
            return None

        ga_offset = article_text.find('{{good article}}') # Check if the star is already in the article
        if ga_offset == -1:
            if GA_config.is_live:
                # The star should be after the short description, DISPLAYTITLE, and hatnotes if they exist.
                hatnotes = GAN.get_hatnote_templates()
                allowable_templates = hatnotes + ['DISPLAYTITLE', 'Short description']
                insert_offset = GAN.offset_after_leading_templates(article_text, allowable_templates)
                article_page.text = article_text[:insert_offset] + "{{good article}}\n" + article_text[insert_offset:]
                GAN.log(conn, "add_GA_star", self.title, "new article text is" + article_page.text[:200] + " ...")
                if not save_page_report_operational(
                    conn,
                    article_page,
                    "Add good article icon",
                    "Nom.add_GA_star",
                    self.title,
                    "Error saving article page while adding good article icon",
                    minor=False,
                ):
                    return None
                article_page = pywikibot.Page(site, self.title)  # Now the star is added, refresh the page since we want the newest revid for oldid
        try:
            oldid = article_page.latest_revision.revid
        except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError, pywikibot.exceptions.Error) as e:
            GAN.report_operational_issue(
                conn,
                "Nom.add_GA_star",
                self.title,
                f"Error retrieving latest revision while adding GA star: {type(e).__name__}: {e}",
            )
            return None
        talk_page = pywikibot.Page(site,'Talk:' + self.title)
        try:
            talk_page_text = talk_page.text
        except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError, pywikibot.exceptions.Error) as e:
            GAN.report_operational_issue(
                conn,
                "Nom.add_GA_star",
                f"Talk:{self.title}",
                f"Error reading talk page while adding GA oldid: {type(e).__name__}: {e}",
            )
            return None

        GAN_re = re.search('{{GA\|', talk_page_text)
        if GAN_re is None:
            # Check if it was added to article history  -- if it was we don't have an error
            if talk_page_text.lower().find("{{article history") < 0 and talk_page_text.find("/GA" + str(self.page_num)) < 0:
                GAN.log(
                    conn,
                    "add_GA_star",
                    self.title,
                    "Can't find GA template or article history link in Talk:" + self.title,
                )
            return None
        GAN_start = GAN_re.span()[0]
        GAN_text = talk_page_text[GAN_start:] # Strips everything before the template
        GAN_text = (GAN.find_enclosed_string(GAN_text))[0] # This means GAN_text has the GA template text and nothing else
        if GAN_text.find("oldid") < 0: # Don't add oldid if it's already there
            new_GAN_text = GAN_text[0:-2] + "|oldid=" + str(oldid) + "}}"
            talk_page.text = talk_page_text[:GAN_re.span()[0]] + new_GAN_text + talk_page_text[GAN_re.span()[0] + len(GAN_text):]
            if GA_config.is_live:
                if not save_page_report_operational(
                    conn,
                    talk_page,
                    "Add oldid for good article",
                    "Nom.add_GA_star",
                    f"Talk:{self.title}",
                    "Error saving talk page while adding oldid for good article",
                ):
                    return None
                
    def _get_latest_failed_snapshot_ts(self, conn):
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        sql = (
            "select snapshot_ts from " + GA_config.strings['nominations table name'] +
            " where title = '" + self.title.replace("'", "''") + "'" +
            " and page = " + str(self.page_num) +
            " and status = 'F'" +
            " order by snapshot_ts desc limit 1"
        )
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("get_latest_failed_snapshot_ts", sql, e)
            return None

        row = cursor.fetchone()
        if row is None:
            return None
        return row['snapshot_ts']

    def _get_article_page_for_oldid_lookup(self):
        site = get_enwiki_site()

        if getattr(self, "article_page_id", None) is not None:
            try:
                return pywikibot.Page(site, pageid=int(self.article_page_id))
            except (pywikibot.exceptions.Error, TypeError, ValueError):
                pass

        return pywikibot.Page(site, self.title)

    def _get_latest_article_oldid_before_ts(self, snapshot_ts):
        if snapshot_ts is None:
            return None

        article_page = self._get_article_page_for_oldid_lookup()

        try:
            if not article_page.exists():
                return None
        except pywikibot.exceptions.Error:
            return None

        try:
            rev_iter = article_page.revisions(total=1, endtime=snapshot_ts, content=False)
            rev = next(rev_iter, None)
        except (pywikibot.exceptions.Error, StopIteration):
            return None

        if rev is None:
            return None

        return rev.revid

    def add_failedga_oldid(self, conn):
        site = get_enwiki_site()
        talk_page = pywikibot.Page(site, f"Talk:{self.title}")

        try:
            talk_text = talk_page.text
        except pywikibot.exceptions.Error as e:
            print(f"[DEBUG] add_failedga_oldid: could not read talk page for {self.title}: {type(e).__name__}: {e}")
            GAN.log(conn, "add_failedga_oldid", self.title, f"Could not read talk page: {e}")
            return False

        code = mwparserfromhell.parse(talk_text)
        target_template = None

        for tpl in code.filter_templates():
            name = str(tpl.name).strip().replace("_", " ").lower()
            if name not in ("failedga", "failed ga"):
                continue

            if not tpl.has("page"):
                continue

            page_val = str(tpl.get("page").value).strip()
            m = re.search(r"\d+", page_val)
            if m is None or m.group(0) != str(self.page_num):
                continue

            if tpl.has("oldid") and str(tpl.get("oldid").value).strip() != "":
                print(f"[DEBUG] add_failedga_oldid: FailedGA already has oldid for {self.title} page {self.page_num}")
                GAN.log(conn, "add_failedga_oldid", self.title, f"FailedGA already has oldid for page {self.page_num}")
                return False

            target_template = tpl
            break

        if target_template is None:
            print(f"[DEBUG] add_failedga_oldid: no matching FailedGA found for {self.title} page {self.page_num}")
            GAN.log(conn, "add_failedga_oldid", self.title, f"No matching FailedGA without oldid found for page {self.page_num}")
            return False

        snapshot_ts = self._get_latest_failed_snapshot_ts(conn)
        if snapshot_ts is None:
            print(f"[DEBUG] add_failedga_oldid: no failed snapshot_ts found for {self.title} page {self.page_num}")
            GAN.log(conn, "add_failedga_oldid", self.title, f"No failed snapshot_ts found for page {self.page_num}")
            return False

        oldid = self._get_latest_article_oldid_before_ts(snapshot_ts)
        if oldid is None:
            print(f"[DEBUG] add_failedga_oldid: no article oldid found for {self.title} page {self.page_num} before {snapshot_ts}")
            GAN.log(conn, "add_failedga_oldid", self.title, f"No article oldid found at or before failed snapshot_ts for page {self.page_num}")
            return False

        if target_template.has("oldid"):
            target_template.get("oldid").value = str(oldid)
        else:
            target_template.add("oldid", str(oldid))

        new_text = str(code)
        if new_text == talk_text:
            print(f"[DEBUG] add_failedga_oldid: no text change for {self.title} page {self.page_num}")
            return False

        talk_page.text = new_text
        if not save_page_report_operational(
            conn,
            talk_page,
            "Add oldid to FailedGA template",
            "Nom.add_failedga_oldid",
            f"Talk:{self.title}",
            "Error saving talk page while adding oldid to FailedGA template",
        ):
            return False

        print(f"[DEBUG] add_failedga_oldid: added oldid {oldid} to FailedGA for {self.title} page {self.page_num}")
        GAN.log(conn, "add_failedga_oldid", self.title, f"Added oldid {oldid} to FailedGA for page {self.page_num}")
        return True

    def update_users(self, conn, users, name_changes, review_stats, wbgan):
        site = get_enwiki_site()

        if self.nominator not in users:
            self.nominator_reviews = review_stats.get_review_count(self.nominator, name_changes)
            self.nominator_GAs = WBGAN.get_GA_count(wbgan, self.nominator, name_changes)

            u = pywikibot.User(site, 'User:' + self.nominator)

            # Tri-state result:
            #   Page object -> redirect target resolved
            #   False       -> definitely not a redirect / page absent
            #   None        -> operational failure while checking
            target_user = GAN.get_link_redirect_target(conn, 'User:' + self.nominator)
            redirect_lookup_failed = (target_user is None)

            GAN.log(conn, "update_users", self.title, str(target_user))

            if target_user not in [None, False]:
                GAN.log(conn, "update_users", self.title, f"find offset for slash = {target_user.title().find('/')}")

            if target_user not in [None, False] and target_user.title().find("/") < 0:
                # We don't want to follow the redirect if it has a slash because that's not a real user page
                u_title = target_user.title()
                if u_title.find("#") > 0:
                    # Get rid of any section heading part of the user page name
                    u_title = u_title[:u_title.find("#")]
                u = pywikibot.User(site, u_title.replace(" talk", ""))

            GAN.log(conn, "update_users", self.title, f"nominator = {self.nominator}")
            GAN.log(conn, "update_users", self.title, f"u = {u.username}")
            if target_user is None:
                GAN.log(conn, "update_users", self.title, "target_user = operational failure")
            elif target_user is False:
                GAN.log(conn, "update_users", self.title, "target_user = no redirect target")
            else:
                GAN.log(conn, "update_users", self.title, f"target_user = {target_user.title()}")

            u_last_edit = None
            last_edit_lookup_failed = False
            try:
                u_last_edit = u.last_edit
            except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError) as e:
                GAN.report_operational_issue(
                    conn,
                    "update_users:exceptions",
                    self.title,
                    f"Pywikibot server or API exception when trying to get last edit for user {u.username}: {type(e).__name__}: {e}",
                )
                last_edit_lookup_failed = True

            if u_last_edit is None or redirect_lookup_failed or last_edit_lookup_failed:
                users[self.nominator] = {
                    'reviews': 0,
                    'GAs': 999,
                    'edit_age': self.nominator_edit_age,
                }

                # Only report an editor-facing invalid nominator when we did NOT
                # hit an operational failure.  A transient API problem should not
                # be surfaced as a malformed template/user parameter.
                if u_last_edit is None and not redirect_lookup_failed and not last_edit_lookup_failed:
                    report_message(
                        conn,
                        BotMessage(
                            kind=MessageKind.EDITOR_ERROR,
                            scope=MessageScope.NOMINATION,
                            short_text="Invalid or unrecognized nominator parameter in the GA nomination template",
                            source="Nom.update_users",
                            title=self.title,
                            page_no=self.page_num,
                            nomination_obj=self,
                            gan_error_text=(
                                f"[[{self.title}]] / {self.page_num} has an invalid or unrecognized "
                                f"nominator parameter in the GA nomination template. The user may have been renamed; if so, see "
                                f"[[User:ChristieBot#What to do if your username changes]] for how to fix this."
                            ),
                        ),
                    )
            else:
                ule = u_last_edit[2]
                ule_delta = datetime.datetime.utcnow() - ule
                self.nominator_edit_age = ule_delta.days
                users[self.nominator] = {
                    'reviews': self.nominator_reviews,
                    'GAs': self.nominator_GAs,
                    'edit_age': self.nominator_edit_age,
                }

        nominator_info = users[self.nominator]
        self.nominator_reviews = nominator_info['reviews']
        self.nominator_GAs = nominator_info['GAs']
        self.nominator_edit_age = nominator_info['edit_age']

        if self.reviewer is not None and self.reviewer != '' and self.reviewer not in users:
            self.reviewer_reviews = review_stats.get_review_count(self.reviewer, name_changes)
            reviewer_gas = WBGAN.get_GA_count(wbgan, self.reviewer, name_changes)
            ur = pywikibot.User(site, 'User:' + str(self.reviewer))

            ur_last_edit = None
            try:
                ur_last_edit = ur.last_edit
            except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError) as e:
                GAN.report_operational_issue(
                    conn,
                    "update_users:exceptions",
                    self.title,
                    f"Pywikibot server or API exception when trying to get last edit for reviewer {ur.username}: {type(e).__name__}: {e}",
                )
                ur_last_edit = 'Error'

            reviewer_edit_age = 0
            if ur_last_edit not in [None, 'Error']:
                ure = ur_last_edit[2]
                reviewer_delta = datetime.datetime.utcnow() - ure
                reviewer_edit_age = reviewer_delta.days

            users[self.reviewer] = {
                'reviews': self.reviewer_reviews,
                'GAs': reviewer_gas,
                'edit_age': reviewer_edit_age,
            }

        # The next calls may not be needed as I believe the recalc call in GANbot brings all this up to date.
        if self.reviewer is not None and self.reviewer != '':
            reviewer_info = users[self.reviewer]
            self.reviewer_reviews = reviewer_info['reviews']
            self.reviewer_GAs = reviewer_info['GAs']
            self.reviewer_edit_age = reviewer_info['edit_age']

        self.recalculate_RG()
        self.recalculate_R_plus_one_over_G()
        self.recalculate_custom_sort()

    def print_GAN_entry(self):
        def review_count_text(count):
            if count == 1:
                return "1 review"
            return f"{count} reviews"

        def ga_count_text(count):
            if count == 1:
                return "1 GA"
            return f"{count} GAs"

        entry = []
        gan_entry_1 = f"# {{{{GANentry|1={self.title}|2={self.page_num}|shortdesc={self.shortdesc}"

        # Build optional parameters (exists/msg) without changing output when empty
        ganentry_opts = []
        if self.status in ('H', 'R', '2'):
            ganentry_opts.append("exists=yes")

        # Combine warnings and nomination-level messages into msg=.
        # Deduplicate while preserving order so the same issue does not
        # appear twice if it was recorded through both paths.
        all_msgs = []
        seen_msgs = set()

        for msg_list in (self.warnings, self.msgs):
            if not msg_list:
                continue
            for msg in msg_list:
                if msg not in seen_msgs:
                    seen_msgs.add(msg)
                    all_msgs.append(msg)

        if all_msgs:
            msg_text = "; ".join(all_msgs).replace("|", "{{!}}")
            ganentry_opts.append("msg=" + "{{red|'''" + msg_text + "'''}}")

        if ganentry_opts:
            gan_entry_2 = "|" + "|".join(ganentry_opts) + "}}"
        else:
            gan_entry_2 = "}}"

        gan_entry_3 = f" ({review_count_text(self.nominator_reviews)}, "
        gan_entry_4 = f"{ga_count_text(self.nominator_GAs)}) "
        gan_entry_5 = (
            f"[[User:{self.nominator}|{self.nominator}]] "
            f"([[User talk:{self.nominator}|talk]]) "
            f"{self.nomination_ts.strftime('%H:%M, %-d %B %Y (UTC)')}"
        )
        entry.append(gan_entry_1 + gan_entry_2 + gan_entry_3 + gan_entry_4 + gan_entry_5)

        if self.status in ('H', 'R', '2'):
            display_ts = self.review_started_ts
            entry_status = ''
            if self.status == 'H':
                display_ts = self.hold_ts
                entry_status = '|status=on hold'
            elif self.status == '2':
                display_ts = self.second_opinion_ts
                entry_status = '|status=2nd opinion'

            display_ts_string = 'Unknown timestamp'
            if display_ts is not None:
                display_ts_string = display_ts.strftime("%H:%M, %-d %B %Y (UTC)")

            gar_entry_1 = "#:{{GAReview" + entry_status + "}} "
            gar_entry_2 = f"({review_count_text(self.reviewer_reviews)}, "
            gar_entry_3 = f"{ga_count_text(self.reviewer_GAs)}) "
            gar_entry_4 = (
                f"[[User:{self.reviewer}|{self.reviewer}]] "
                f"([[User talk:{self.reviewer}|talk]]) "
                f"{display_ts_string}"
            )
            entry.append(gar_entry_1 + gar_entry_2 + gar_entry_3 + gar_entry_4)

        if self.note != '':
            entry.append(f"#: '''Note:''' {self.note}")

        if self.nominator_edit_age > GA_config.inactivity_age:
            entry.append(f'#: [[File:Exclamation mark 2.svg|14px]]Nominator inactive for {self.nominator_edit_age} days')

        if self.reviewer_edit_age > GA_config.inactivity_age and self.status != '2':
            entry.append(f'#: [[File:Exclamation mark 2.svg|14px]]Reviewer inactive for {self.reviewer_edit_age} days')

        return "\n".join(entry)

    def is_transcluded_text(self, talk_text):
        transclusion = f"{{{{Talk:{self.title}/GA{self.page_num}}}}}"
        return transclusion in talk_text

    def is_transcluded(self):
        site = get_enwiki_site()
        talk_page = pywikibot.Page(site, 'Talk:' + self.title)
        return self.is_transcluded_text(talk_page.text)

    def _update_nominee_status_in_talk_text(self, talk_text):
        """
        If the GA nominee template exists in talk_text, update its status parameter to self.status_template_string.
        Returns: (updated_talk_text, new_GAN_text, found_template)
        - updated_talk_text is the full talk page text (may be unchanged)
        - new_GAN_text is the modified nominee template text ('' if not modified)
        - found_template indicates whether a GA nominee template was found
        """
        gan_re = re.search(r'\{\{[\s_]*(?:(?:good[\s_]+article)|(?:ga))[\s_]*nominee\b', talk_text, flags=re.IGNORECASE)
        if gan_re is None:
            return talk_text, '', False

        gan_start = gan_re.span()[0]
        gan_tail = talk_text[gan_start:]
        gan_text = (GAN.find_enclosed_string(gan_tail))[0]  # full nominee template

        x = talk_text[:gan_start]                     # before template
        y = gan_text                                  # template
        z = talk_text[len(x) + len(y):]               # after template

        status_match = re.search(r'\|[\s]*status[\s]*=[\s]*[^\|\}]*(\||\}\})', gan_text)
        if status_match is None:
            report_message(
                conn,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.NOMINATION,
                    short_text="Could not find status parameter in GA nominee template",
                    source="Nom._update_nominee_status_in_talk_text",
                    title=self.title,
                    nomination_obj=self,
                    gan_error_text=(
                        f"\nCould not find status parameter in template in Talk:{self.title} when trying to update status"
                    ),
                ),
            )
            return talk_text, '', True

        # If we're transcluding a review and status is blank, set it to onreview
        if self.status == '':
            self.update_status('R')

        trailing_template_text = gan_text[status_match.span()[1]-1:]  # works if status parameter not last
        if gan_text[status_match.span()[1] - 1] != "|":               # found trailing braces instead of pipe
            trailing_template_text = "}}"

        new_gan_text = gan_text[0:status_match.span()[0]] + "|status=" + self.status_template_string + trailing_template_text
        new_talk_text = x + new_gan_text + z
        return new_talk_text, new_gan_text, True
    
    def _handle_missing_nominee_template(self, conn, talk_page_text):
        """
        Called when GA nominee template is missing.
        Logs and appends errors exactly like the inline transclude() code.
        Returns nothing (side effects only), matches current behavior.
        """
        fga_re = re.search(
            rf'{{{{Failed[ ]?GA[^\}}]*page\s*=\s*{self.page_num}[^\}}]*\}}\}}',
            talk_page_text,
        )
        if fga_re is None:
            GAN.log(conn, "transclude", str(self.title), "GA nominee template not on talk page -- couldn't find Failed GA")
            ah_re = re.search(
                rf'{{{{article[ ]?history[^\}}]*action.link\s*=\s*talk:{self.title.lower()}/ga{self.page_num}',
                talk_page_text.lower(),
            )
            if ah_re is None:
                GAN.log(conn, "transclude", str(self.title), "GA nominee template not on talk page  -- couldn't find Article history")
                site = get_enwiki_site()
                talk_page = pywikibot.Page(site, f"Talk:{self.title}")
                if not Nom.is_a_GA(talk_page):
                    report_message(
                        conn,
                        BotMessage(
                            kind=MessageKind.EDITOR_ERROR,
                            scope=MessageScope.NOMINATION,
                            short_text="Could not find GA nominee template on talk page when trying to update status",
                            source="Nom._handle_missing_nominee_template",
                            title=self.title,
                            nomination_obj=self,
                            gan_error_text=(
                                f"\nCould not find nominee template in Talk:{self.title} when trying to update status"
                            ),
                        ),
                    )
            else:
                GAN.log(conn, "transclude", str(self.title), "Found article history")
        else:
            GAN.log(conn, "transclude", str(self.title), "Found Failed GA")

    def _ensure_nominator_line_on_review_page(self, conn):
        """
        Ensure the review page contains a nominator line.
        Mirrors the current transclude() behavior:
        - If no 'Reviewer:' line, log and do nothing
        - If nominator line already present, log and do nothing
        - Otherwise insert a formatted nominator line before the reviewer line and save
        """
        site = get_enwiki_site()
        review_page = pywikibot.Page(site, self.review_page_name)

        try:
            review_text = review_page.text
        except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError, pywikibot.exceptions.Error) as e:
            GAN.report_operational_issue(
                conn,
                "Nom._ensure_nominator_line_on_review_page",
                self.review_page_name,
                f"Error reading review page while ensuring nominator line: {type(e).__name__}: {e}",
            )
            return False

        reviewer_line_re = re.search(r"'''Reviewer:'''", review_text)
        nominator_line_re = re.search(r"'''Nominator:'''", review_text)

        if reviewer_line_re is None:
            GAN.log(conn, "transclude", "checking for reviewer line", "No reviewer line found")
            return False

        if nominator_line_re is not None:
            GAN.log(conn, "transclude", "checking for nominator line", "Nominator line already added")
            return False

        reviewer_line_start = reviewer_line_re.span()[0]
        first_part = review_text[:reviewer_line_start]
        last_part = review_text[reviewer_line_start:]

        nom_line = (
            f"'''Nominator:''' {{{{User|{self.nominator}}}}} "
            f"{self.nomination_ts.strftime('%H:%M, %-d %B %Y (UTC)')}\n\n"
        )

        review_page.text = first_part + nom_line + last_part
        return save_page_report_operational(
            conn,
            review_page,
            "Adding nominator information",
            "Nom._ensure_nominator_line_on_review_page",
            self.review_page_name,
            "Error saving review page while adding nominator information",
        )

    def transclude(self, conn):  # Add the new review page to the article talk page and update the status
        site = get_enwiki_site()
        talk_page = pywikibot.Page(site, f"Talk:{self.title}")
        try:
            talk_page_text = talk_page.text
        except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError, pywikibot.exceptions.Error) as e:
            GAN.report_operational_issue(
                conn,
                "Nom.transclude",
                f"Talk:{self.title}",
                f"Error reading talk page before transclusion: {type(e).__name__}: {e}",
            )
            return False
        already_transcluded = self.is_transcluded_text(talk_page_text)
        testing_page = pywikibot.Page(site, "User talk:ChristieBot/Test")
        GAN_re = re.search(r'\{\{[\s_]*(?:(?:good[\s_]+article)|(?:ga))[\s_]*nominee\b', talk_page_text)  # use already-fetched text
        update_status = True
        new_GAN_text = ''
        transclusion = ''
        # Log some basic information about the transclusion we're about to try to perform
        GAN.log(
            conn,
            "transclude",
            str(self.title),
            f"nominator is {self.nominator}; status is {self.status}; "
            f"page is {self.page_num}; already transcluded? {already_transcluded}",
        )
        if GAN_re is None:
            update_status = False
            self._handle_missing_nominee_template(conn, talk_page_text)
        else:
            # Update status in the nominee template
            talk_page_text, new_GAN_text, _found = self._update_nominee_status_in_talk_text(talk_page_text)
            talk_page.text = talk_page_text
        # Status is either updated or we skipped it, and the talk page text is not saved if it was updated.
        # Now append the transclusion, but only if not already transcluded
        talk_page_is_editable = True
        GAN.log(
            conn,
            "transclude:protected page",
            self.title,
            f"Before check for whether it's transcluded: talk_page_is_editable is {talk_page_is_editable}",
        )
        if not already_transcluded:
            transclusion = f"\n{{{{Talk:{self.title}/GA{self.page_num}}}}}\n"
            try:
                GAN.log(conn, "transclude:protected page", self.title, "About to add transclusion to text")
                talk_page.text += transclusion
            except pywikibot.exceptions.UnsupportedPageError as e:
                GAN.log(conn, "transclude:protected page", self.title, f"Can't transclude the review: {e}")
                talk_page_is_editable = False

            if GA_config.is_live and talk_page_is_editable:
                if not save_page_report_operational(
                    conn,
                    talk_page,
                    "Transcluding GA review",
                    "Nom.transclude",
                    f"Talk:{self.title}",
                    "Error saving talk page while transcluding GA review",
                ):
                    return False

        if GA_config.is_live:
            # Do this regardless of whether the review was already transcluded
            self._ensure_nominator_line_on_review_page(conn)
        else:
            testing_page.text += f"==Transcluding GA review for {self.title}=="
            if already_transcluded:
                testing_page.text += "\nNot transcluding review -- already transcluded"
            else:
                testing_page.text += f"\nTransclusion text: </nowiki>{transclusion}</nowiki>"
            testing_page.text += f"\nNew status text: <nowiki>{new_GAN_text}</nowiki>"
            save_page(testing_page, f"Transcluding GA review for {self.title}")
        status_summaries = {
            'R': "On review",
            'H': "On review and on hold",
            '2': "On review and second opinion",
        }
        prefix = status_summaries.get(self.status)
        if prefix:
            self.edit_summary = f"{prefix} [[{self.title}]] by {self.reviewer}"
        return True

    def add_a_review(self, conn): # Add a record to the reviews table.  Should only be called at the time the article is placed in "on review" status.
        # Check the article doesn't already have a review.  If it does, only insert it if the reviewer is different.
        review_inserted = False
        sql = "select reviewer from " + GA_config.strings['GA reviews table name'] + " where article_title = '" + self.title.replace("'","''") + "' and page = " + str(self.page_num)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("GANbot: add_a_review",sql,e)
            GAN.log(conn, "add_a_review","fetching reviewer",str(e))
            return False
        if cursor.rowcount == 0:
            # Here we didn't find any reviews so we can just insert.  
            insert_review = True
        else:
            # Iterate through the reviews we find.  Log each one.  If none match the reviewer we were passed, insert the review record.
            insert_review = True
            for row in cursor.fetchall():
                GAN.log(
                    conn,
                    "add_a_review",
                    self.title,
                    "Found prior review for " + str(self.title) + '/' + str(self.page_num) + " by " + str(row['reviewer']),
                )
                if row['reviewer'] == self.reviewer:
                    insert_review = False
        if insert_review:
            if self.review_started_ts is None:
                GAN.log(
                    conn,
                    "add_a_review",
                    self.title,
                    "Review has not been started for " + str(self.title),
                )
            else:
                rst_string = self.review_started_ts.strftime("%Y-%m-%d %H:%M:%S")
                sql = "insert into " + GA_config.strings['GA reviews table name'] + " (reviewer, article_title, page, review_ts) values ('" + self.reviewer.replace("'","''") + "','" + self.title.replace("'","''") + "'," + str(self.page_num) + ",'" + rst_string + "')"
                #sql = "insert into " + GA_config.strings['GA reviews table name'] + " (reviewer, article_title, page, review_ts) values ('" + self.reviewer.replace("'","''") + "','" + self.title.replace("'","''") + "'," + str(self.page_num) + ",'" + str(self.review_started_ts) + "')"
                #GAN.log(conn, "add_a_review","inserting review",sql)
                cursor = conn.cursor(pymysql.cursors.DictCursor)
                try:
                    cursor.execute(sql)
                except pymysql.Error as e:
                    GAN.notify_error("add_a_review",sql,e)
                    conn.rollback()
                    return False
                conn.commit()
                review_inserted = True
        return review_inserted

    def save_nomination_state(self, conn, name_changes, wbgan, review_stats): # save the current state of the nomination to the nominations table
        cursor = conn.cursor()
        rst_string = 'null'
        if self.review_started_ts is not None:
            rst_string =  self.review_started_ts.strftime("%Y-%m-%d %H:%M:%S")
            rst_string = "'" + rst_string + "'"
        ht_string = 'null'
        if self.hold_ts is not None:
            ht_string =  self.hold_ts.strftime("%Y-%m-%d %H:%M:%S")
            ht_string = "'" + ht_string + "'"
        sot_string = 'null'
        if self.second_opinion_ts is not None:
            sot_string =  self.second_opinion_ts.strftime("%Y-%m-%d %H:%M:%S") 
            sot_string = "'" + sot_string + "'"
        if self.reviewer is None:
            self.reviewer = ''
        if self.note is None:
            self.note = ''
        if self.shortdesc is None:
            self.shortdesc = ''

        # Guard against overlong free-text fields causing the nominations-table
        # insert to fail. These are recoverable user-input problems, so truncate
        # rather than treating them as bot bugs.
        NOTE_DB_MAXLEN = 1000        # adjust if DB schema uses a different length
        SHORTDESC_DB_MAXLEN = 255   # adjust if DB schema uses a different length

        if len(self.note) > NOTE_DB_MAXLEN:
            original_len = len(self.note)
            self.note = self.note[:NOTE_DB_MAXLEN]
            #GA_config.current_errors.append(
            #    f"[[{self.title}]] / {self.page_num} has a note longer than "
            #    f"{NOTE_DB_MAXLEN} characters; it was truncated for database save\n"
            #)
            GAN.log(
                conn,
                "save_nomination_state",
                self.title,
                f"Truncated note from {original_len} to {NOTE_DB_MAXLEN} characters before DB insert",
            )

        if len(self.shortdesc) > SHORTDESC_DB_MAXLEN:
            original_len = len(self.shortdesc)
            self.shortdesc = self.shortdesc[:SHORTDESC_DB_MAXLEN]
            #GA_config.current_errors.append(
            #    f"[[{self.title}]] / {self.page_num} has a shortdesc longer than "
            #    f"{SHORTDESC_DB_MAXLEN} characters; it was truncated for database save\n"
            #)
            GAN.log(
                conn,
                "save_nomination_state",
                self.title,
                f"Truncated shortdesc from {original_len} to {SHORTDESC_DB_MAXLEN} characters before DB insert",
            )

        article_page_id_string = 'null'
        if self.article_page_id is not None:
            article_page_id_string = str(self.article_page_id)
        log_msg = (
            f"title is {self.title}; article_page_id is {self.article_page_id}; page is {self.page_num}; "
            f"nominator is {self.nominator}; nomination_ts is {self.nomination_ts}; "
            f"status is {self.status}; reviewer is {self.reviewer}; subtopic is {self.subtopic}; "
            f"note is {self.note}; review_started_ts is {self.review_started_ts}; "
            f"hold_ts is {self.hold_ts}; second_opinion_ts is {self.second_opinion_ts}; "
            f"shortdesc is {self.shortdesc}; nominator_reviews is {self.nominator_reviews}; "
            f"nominator_GAs is {self.nominator_GAs}"
        )
        GAN.log(conn,"save_nomination_state", "N/A", log_msg)
        sql = "insert into " + GA_config.strings['nominations table name'] + " (title, article_page_id, page, nominator, nomination_ts, status, reviewer, subtopic, note, review_started_ts, hold_ts, second_opinion_ts, shortdesc, nominator_reviews, nominator_GAs) values "
        sql += "('" + self.title.replace("'","''") + "'," + article_page_id_string + "," + str(self.page_num) + ",'" + self.nominator.replace("'","''") + "','" + str(self.nomination_ts) + "','" + self.status.replace("'","''") + "','" + self.reviewer.replace("'","''") + "','" + self.subtopic.replace("'","''") + "','" + self.note.replace("'","''") + "'," + rst_string + "," + ht_string + "," + sot_string + ",'" + self.shortdesc.replace("'","''") + "'," + str(review_stats.get_review_count(self.nominator, name_changes)) + "," + str(WBGAN.get_GA_count(wbgan, self.nominator, name_changes)) + ")"
        #print(sql)
        GAN.log(conn, "save_nomination_state","inserting nomination",sql)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("save",sql,e)
        conn.commit()
        return(cursor.rowcount)
        
    def update_status(self, new_status):
        # Status definitions are:
        # R -- on review. This requires that a review page exists.  If it doesn't exist, the page is not on review.  Note that a page may have been deleted.
        # H -- on hold.  Same as on review but the GA nominee status is set to onhold.  
        # 2 -- second opinion.  Same as on review but the GA nominee status is set to 2ndopinion.
        # P -- the reviewer passed the GAN.  There should be no GA nominee template.  The bot detects a pass by finding a GA template instead of a GA nominee template
        # '' -- empty string status.  This means the article is nominated but is not being reviewed.  This is inconsistent with the existence of a review page.
        # X -- the nomination has been removed.  This happens if the GA nominee status is deleted.  It should also happen if the review page is deleted.
        self.status_link_url = 'https://en.wikipedia.org/w/index.php?title=Talk:' + urllib.parse.quote(self.title) + '%2FGA' + str(self.page_num)
        if new_status in ['R','review','onreview']:
            self.status = 'R'
            self.status_string = 'Under review'
            self.status_template_string = 'onreview'
        elif new_status in ['H','hold','onhold']:
            self.status = 'H'
            self.status_string = 'On hold'
            self.status_template_string = 'onhold'
        elif new_status in ['2','2nd opinion','2ndopinion']:
            self.status = '2'
            self.status_string = '2nd opinion'
            self.status_template_string = '2ndopinion'
        elif new_status in ['P','Passed']:
            self.status = 'P'
            self.status_string = 'Passed'
            self.status_template_string = ''
        elif new_status in ['F','Failed']:
            self.status = 'F'
            self.status_string = 'Failed'
            self.status_template_string = ''
        elif new_status in ['X','Removed']:
            self.status = 'X'
            self.status_string = 'Removed'
            self.status_template_string = ''
        elif new_status in ['', None]:
            self.status = ''
            self.status_string = 'Start review'
            self.status_template_string = ''
            self.status_link_url += '&action=edit&editintro=Template:GAN/editintro&preload=Template:GAN/preload'
        return None

    def new_status_message(self, new_status, old_status):
        # returns a string for the edit summary saying what changed
        # Needs the reviewer added for H and R

        def summary_for_status(status, initial=False):
            article = f"[[{self.title}]]"
            shared = {
                "P": f"Passed {article}",
                "F": f"Failed {article}",
                "X": f"Removed {article}",
                "H": f"On hold {article} by {self.reviewer}",
                "R": f"On review {article} by {self.reviewer}",
            }
            if status in shared:
                return shared[status]
            if status == "2":
                if initial:
                    return f"Second opinion requested for {article} by {self.reviewer}"
                return f"2nd opinion {article}"
            if status == "" and initial:
                return f"New {article} ({self.subtopic})"
            return None

        if old_status == new_status:  # Should never happen
            self.edit_summary = "No change"
            return

        if old_status is None:
            summary = summary_for_status(new_status, initial=True)
            if summary is not None:
                self.edit_summary = summary
            return

        summary = summary_for_status(new_status, initial=False)
        if summary is not None:
            self.edit_summary = summary
        elif new_status == '':
            if old_status == "H":
                self.edit_summary = f"No longer on hold [[{self.title}]]"
            elif old_status == "2":
                self.edit_summary = f"No longer on second opinion [[{self.title}]]"
            elif old_status == "R":
                self.edit_summary = f"No longer on review [[{self.title}]]"
        else:
            self.edit_summary = f"Status changed from <{old_status}> to <{new_status}> for [[{self.title}]]"
  
    def tell_nominator(self, conn):  # Leave the nominator a talk page message about the state of the nomination
        GAN.log(conn, "tell_nominator", self.title, "Starting")

        if (
            self.reviewer in GA_config.reviewers_who_notify_nominators
            or self.nominator in GA_config.nominators_who_have_opted_out_of_notifications
        ):
            return None

        if self.status == 'X':
            return None

        site = get_enwiki_site()
        title = self.title
        page = str(self.page_num)

        status_map = {
            'H': ("|result=hold", " has been placed on hold"),
            'P': ("|result=pass", " has passed"),
            'R': ("", " is under review"),
            'F': ("|result=fail", " has failed"),
        }
        result, edit_summary_status = status_map.get(self.status, ("", ""))

        msg = (
            f"\n\n{{{{subst:GANotice|article={title}|days=7{result}|reviewlink=Talk:{title}/GA{page}}}}} "
            f"<!-- Template:GANotice --> <small>Message delivered by [[User:ChristieBot|ChristieBot]], "
            f"on behalf of [[User:{self.reviewer}|{self.reviewer}]]</small> -- "
            f"[[User:{self.reviewer}|{self.reviewer}]] ([[User talk:{self.reviewer}|talk]]) ~~~~~\n"
        )

        talk_page_name = f"User talk:{self.nominator}" if GA_config.is_live else GA_config.strings['GA nominator talk page']
        talk_page = pywikibot.Page(site, talk_page_name)
        try:
            talk_page.text += msg
        except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError, pywikibot.exceptions.Error) as e:
            GAN.report_operational_issue(
                conn,
                "Nom.tell_nominator",
                talk_page_name,
                f"Error reading nominator talk page before notification save for {title}/{self.status_string}: {type(e).__name__}: {e}",
            )
            return None

        summary = f"Your [[WP:GA|GA]] nomination of [[{title}]]{edit_summary_status}"

        if not save_page_report_operational(
            conn,
            talk_page,
            summary,
            "Nom.tell_nominator",
            talk_page_name,
            f"Error saving nominator talk-page notification for {title}/{self.status_string}",
            minor=False,
        ):
            return None

        return None

    def compare(self, other_nom):  # returns a dictionary of diffs between this nomination and a dict of active_nomination values
        # Keep output shape identical to the old implementation, but reduce repetitive code.
        # NOTE: snapshot_ts is intentionally not compared (matches old behavior).
        matches = {
            'title': True, 'page': True, 'nomination_ts': True, 'nominator': True, 'status': True, 'reviewer': True,
            'subtopic': True, 'note': True, 'shortdesc': True, 'snapshot_ts': True, 'review_started_ts': True,
            'hold_ts': True, 'second_opinion_ts': True
        }

        # reviewer special-case: treat None (Python) and '' (DB) as equivalent
        def _reviewer_eq(a, b):
            if a is None and b == '':
                return True
            return a == b

        comparisons = {
            'title': (self.title, other_nom['title']),
            'page': (str(self.page_num), str(other_nom['page'])),
            'nomination_ts': (self.nomination_ts, other_nom['nomination_ts']),
            'nominator': (self.nominator, other_nom['nominator']),
            'status': (self.status, other_nom['status']),
            'shortdesc': (self.shortdesc, other_nom['shortdesc']),
            'subtopic': (self.subtopic, other_nom['subtopic']),
            'note': (self.note, other_nom['note']),
            'review_started_ts': (self.review_started_ts, other_nom['review_started_ts']),
            'hold_ts': (self.hold_ts, other_nom['hold_ts']),
            'second_opinion_ts': (self.second_opinion_ts, other_nom['second_opinion_ts']),
        }

        for field, (a, b) in comparisons.items():
            if a != b:
                matches[field] = False

        if not _reviewer_eq(self.reviewer, other_nom['reviewer']):
            matches['reviewer'] = False

        return matches
    
    def compare_old(self, other_nom): # returns a dictionary of diffs between this nomination and a dictionary of active_nomination values
        matches = {'title': True, 'page': True, 'nomination_ts': True, 'nominator': True, 'status': True, 'reviewer': True, 'subtopic': True, 'note': True, 'shortdesc': True, 'snapshot_ts': True, 'review_started_ts': True, 'hold_ts': True, 'second_opinion_ts': True}
        if self.title != other_nom['title']:
            matches['title'] = False
        if str(self.page_num) != str(other_nom['page']):
            matches['page'] = False
        if self.nomination_ts != other_nom['nomination_ts']:
            matches['nomination_ts'] = False
        if self.nominator != other_nom['nominator']:
            matches['nominator'] = False
        if self.status != other_nom['status']:
            matches['status'] = False
        if self.reviewer != other_nom['reviewer'] and not (self.reviewer is None and other_nom['reviewer'] == ''):
            matches['reviewer'] = False
        if self.shortdesc != other_nom['shortdesc']:
            matches['shortdesc'] = False
        if self.subtopic != other_nom['subtopic']:
            matches['subtopic'] = False
        if self.note != other_nom['note']:
            matches['note'] = False
        if self.review_started_ts != other_nom['review_started_ts']:
            matches['review_started_ts'] = False
        if self.hold_ts != other_nom['hold_ts']:
            matches['hold_ts'] = False
        if self.second_opinion_ts != other_nom['second_opinion_ts']:
            matches['second_opinion_ts'] = False
        return matches

    def recalculate_custom_sort(self):
        # custom_sort_1 -- New nominators (zero promoted GAs) are first, followed by R_over_G in descending order
        # New nominators are sorted in descending order of number of reviews done, then by age
        # The rest are sorted within R_over_G by ascending number of GAs
        a = ''
        if self.nominator_GAs == 0:
            key1 = '0'
            key2 = str(99999 - self.nominator_reviews)
            key3 = str(99999 - self.age_in_days)
            key4 = self.nomination_ts.strftime("%Y%m%d%H%M%S")
            a = key1 + key2 + key3 + key4
        else:
            key1 = '99'
            key2 = str(90000 - int(100.0 * float(self.R_over_G)))
            key3 = str(10000 + self.nominator_GAs)
            key4 = self.nomination_ts.strftime("%Y%m%d%H%M%S")
            a = key1 + key2 + key3 + key4
        self.custom_sort_1 = a

        self.custom_sort_2 = self.nomination_ts.strftime("%Y%m%d%H%M%S") + self.title

        free_GAs = GA_config.free_GAs
        if int(self.nominator_GAs) <= free_GAs:
            #print("In free branch: nGAs = <" + str(self.nominator_GAs) + ">; free_GAs = " + str(free_GAs) + ">")
            key1 = str(100 + self.nominator_GAs)[1:]
            key2 = str(99999 - self.nominator_reviews)
            #key3 = str(99999 - self.age_in_days)
            key3 = self.nomination_ts.strftime("%Y%m%d%H%M%S")
            a = key1 + key2 + key3
        else:
            #print("In non-free branch")
            key1 = '99'
            key2 = str(90000 - int(100.0 * float(self.R_plus_one_over_G)))
            key3 = str(10000 + self.nominator_GAs)
            #key4 = str(99999 - self.age_in_days)
            key4 = self.nomination_ts.strftime("%Y%m%d%H%M%S")
            key5 = self.title
            a = key1 + key2 + key3 + key4 + key5
        self.custom_sort_1 = a
        #print("custom sort 1 for " + self.title + " is <" + self.custom_sort_1 + ">")

        a = ''
        if self.nominator_GAs == 0:
            key1 = '00'
            key2 = str(99999 - self.nominator_reviews)
            key3 = str(99999 - self.age_in_days)
            key4 = self.nomination_ts.strftime("%Y%m%d%H%M%S")
            a = key1 + key2 + key3 + key4
        else:
            key1 = '99'
            key2 = str(90000 - int(100.0 * float(self.R_plus_one_over_G)))
            #key2 = str(90000 - int(100.0 * float(self.R_over_G)))
            key3 = str(10000 + self.nominator_GAs)
            key4 = self.nomination_ts.strftime("%Y%m%d%H%M%S")
            a = key1 + key2 + key3 + key4

        self.custom_sort_3 = a

        #if self.title in ('Kamil Tolon','Tellico Dam','Renewable energy in Turkey','Cartesian tree'):
        #    print(self.title)
        #    print("reviews: " + str(self.nominator_reviews))
        #    print("nominator_GAs: " + str(self.nominator_GAs))
        #    print("age in days: " + str(self.age_in_days))
        #    print("key1: " + key1)
        #    print("key2: " + key2)
        #    print("key3: " + key3)
        #    print("key4: " + key4)
        #    print("cs3: " + self.custom_sort_3)
        #    print("R_over_G: " + str(self.R_over_G))
        #    print("R_plus_one_over_G: " + str(self.R_plus_one_over_G))

    def recalculate_RG(self):
        R = self.nominator_reviews
        G = self.nominator_GAs
        self.R_over_G = 0.0
        if R > 0 and G == 0:
            self.R_over_G = 'Infinity'
        elif R > 0:
            self.R_over_G = "{:.2f}".format(float(R)/float(G))
        self.R_minus_G = R - G

    def recalculate_R_plus_one_over_G(self):
        R = self.nominator_reviews
        G = self.nominator_GAs
        self.R_plus_one_over_G = 0.0
        if R > 0 and G == 0:
            self.R_plus_one_over_G = 'Infinity'
        #elif R > 0:
        elif G > 0:
            self.R_plus_one_over_G = "{:.2f}".format((float(1.0) + float(R))/float(G))
        self.R_minus_G = R - G

class Nom_list:

    def __init__(self): # Constructor
        self.noms = []
        self.noms_dict = {}

    def add(self, nom): # Add a nom to the dictionary for this list.  Key is a tuple of title and page
        self.noms.append(nom)
        self.noms_dict[(nom.title, nom.page_num)] = nom

    def print_GAN_entries(self, target, sort_order, reverse_bool, review_stats, name_changes): # print a table, include the tabletop, each row, and the table bottom.
        self.noms = sorted(self.noms, key=operator.attrgetter(sort_order),reverse=False)
        section_text = []
        for nom in self.noms:
            section_text.append(nom.print_GAN_entry(review_stats, name_changes))
        return("\n".join(section_text))

class Review_stats:
    # There are three tables that hold reviewing information:
    # * GA_reviewing_baseline -- holds a record for each reviewer, showing how many reviews they had done at the time the table was created.  This should never be updated again.
    # * GA_reviews -- holds one record for each review done since the baseline.  A few records may precede the baseline but the code is written to ignore these.
    # * GA_reviewing -- the current reviewing statistics are in this table.  It can be rebuilt by the update_statistics() method, which adds a count of the reviews in GA_reviews to the baseline.
    # * name_changes -- holds "old_name"/"new_name" pairs.  Used to combine data from an old user name into the newer name

    @classmethod
    def update_statistics(cls, conn): # Delete the GA_reviewing table and recreate it from the baseline plus the table of reviews
        # Note this does *NOT* take into account the name changes.  I think that would make it too complicated.  It does a simple match to the review name; we can address name
        # changes when reporting to the stats page
        sql = "delete from " + GA_config.strings['GA reviewing statistics table name']
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            conn.rollback()
            GAN.notify_error("update_statistics",sql,e)
            return False
        sql = "insert into " + GA_config.strings['GA reviewing statistics table name'] + " select a.reviewer, sum(a.num_reviews) as num_reviews, '" + datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S") + "' as snapshot_ts from ("
        sql += " select binary b.reviewer as reviewer, b.num_reviews from " + GA_config.strings['GA reviewing baseline table name'] + " b"
        sql += " union all"
        sql += " select r.reviewer as reviewer, count(*) as num_reviews from " + GA_config.strings['GA reviews table name'] + " r where r.review_ts > (select max(snapshot_ts) as base_ts from " + GA_config.strings['GA reviewing baseline table name'] + ") and r.superseded_ts is null group by binary r.reviewer"
        sql += ") a group by binary a.reviewer order by sum(a.num_reviews) desc"
        GAN.log(conn,"update_statistics", "N/A","sql is " + sql)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            conn.rollback()
            GAN.notify_error("update_statistics",sql,e)
            return False
        conn.commit()
        # Now read the corrections page and reload the corrections table.
        site = get_enwiki_site()
        grsc_page_title = GA_config.strings['GA reviewing stats corrections page']
        grsc_page = pywikibot.Page(site,grsc_page_title)
        try:
            corrections_text = grsc_page.text
        except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError, pywikibot.exceptions.Error) as e:
            GAN.report_operational_issue(
                conn,
                "Review_stats.update_statistics",
                grsc_page_title,
                f"Error reading GA reviewing statistics corrections page: {type(e).__name__}: {e}",
            )
            return False
        # Delete the existing records
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        sql = "delete from " + GA_config.strings['GA reviewing statistics corrections table name']
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            conn.rollback()
            GAN.notify_error("update_statistics: deleting old corrections",sql,e)
            return False
        GAN.log(conn,"update_statistics", None,"deleted old corrections")
        # Parse the text to find the table and split into rows
        corrections_re = re.search("!Page number\n!Old reviewer\n!New reviewer\n!Comment\n", corrections_text)
        if corrections_re is None:
            pass  # There are no corrections to be made to the statistics
        else:
            remaining_text = corrections_text[corrections_re.span()[1]:]
            corrections_rows = remaining_text.split("\n|-")
            for crow in corrections_rows:
                crow = crow.replace('\n','').replace('|-','').replace('||','|').strip()
                crow = crow[1:]
                crow_values = crow.split('|')
                # Possibly check that the review cited does exist and the old reviewer name does match
                sql = "insert into " + GA_config.strings['GA reviewing statistics corrections table name'] + " (article_title, page_number, old_reviewer, new_reviewer, comment) values     "
                sql += "('" + crow_values[0] + "', " + crow_values[1] + ", '" + crow_values[2] + "','" + crow_values[3] + "','" + crow_values[4] + "')"
                try:
                    cursor.execute(sql)
                except pymysql.Error as e:
                    conn.rollback()
                    GAN.notify_error("update_statistics: inserting correction",sql,e)
                    break
                GAN.log(conn,"update_statistics", None,"inserted a correction")
        conn.commit()
        # Assemble any errors and post them at the end of the corrections page?  Need to delete and rewrite that section if so.
        return Review_stats.write_statistics_page(conn)

    @classmethod
    def write_statistics_page(cls, conn): # write the Wikipedia page that holds the GA reviewing stats
        # Modify the query to include corrections
        sql = "select reviewer, sum(num_reviews) as num_reviews_g from"
        sql += " (select case when n.new_name is null then r.reviewer else n.new_name end as reviewer, r.num_reviews"
        sql += " from " + GA_config.strings['GA reviewing statistics table name'] + " r"
        sql += " left join " + GA_config.strings['name changes table name'] + " n on r.reviewer = n.old_name"
        sql += " union all "
        sql += " select old_reviewer, 0-count(*) as num_reviews from " + GA_config.strings['GA reviewing statistics corrections table name']
        sql += " union all "
        sql += " select new_reviewer, count(*) as num_reviews from " + GA_config.strings['GA reviewing statistics corrections table name']
        sql += " ) a group by a.reviewer order by num_reviews_g desc, a.reviewer"
        GAN.log(conn,"write_statistics", None,"sql is " + sql)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("write_statistics",sql,e)
            return False
        stats_page = ['<table class="wikitable">','<tr><th>No.</th><th>User</th><th>Reviews</th></tr>']
        rank = 1
        ctr = 1
        last_rank_num = 0
        for row in cursor.fetchall():
            if ctr > 1:
                if row['num_reviews_g'] != last_rank_num:
                    rank = ctr
            stats_page.append('<tr> <td>' + str(rank) + '</td><td> [[User:' + row['reviewer'] + '|' + row['reviewer'] + ']] </td> <td> ' + str(row['num_reviews_g']) + ' </td> </tr>')
            ctr += 1
            last_rank_num = row['num_reviews_g']
        stats_page.append('</table>')
        stats_text = '\n'.join(stats_page)
        site = get_enwiki_site()
        grs_page_title = GA_config.strings['GA reviewing stats page']
        grs_page = pywikibot.Page(site,grs_page_title) 
        grs_page.text = stats_text
        try:
            save_page(grs_page, "Updating GA reviewing statistics")
        except Exception as e:
            GAN.report_operational_issue(
                conn,
                "Review_stats.write_statistics_page",
                grs_page_title,
                f"Error saving GA reviewing statistics page: {type(e).__name__}: {e}",
            )
            return False
        return True

    def __init__(self, conn): # New constructor for getting data from the database
        # No attempt is made here to deal with the name changes.  That has to be done by the code that looks up the review counts.

        self.reviewers = {} # Will contain a dictionary of reviewers giving the number of reviews they've done

        sql = "select reviewer, num_reviews from " + GA_config.strings['GA reviewing statistics table name']
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("getting reviewing stats","sql",e)
        result = cursor.fetchall()
        for row in result: # dump the data into a local dictionary for use in the statistics
            self.reviewers[row['reviewer']] = row['num_reviews']        

    def get_review_count(self, user_name, name_changes): # returns the number of reviews for a given user.  Adds the number in the reviewing statistics to the number found for any alternate names.
        reviews = 0
        if user_name in self.reviewers.keys():
            reviews= int(self.reviewers[user_name])
        if user_name in name_changes.keys():
            if name_changes[user_name] in self.reviewers.keys():
                reviews += int(self.reviewers[name_changes[user_name]])
        elif user_name in name_changes.values():
            old_names = [x for x in name_changes.keys() if name_changes[x] == user_name]
            for old_name in old_names:
                if old_name in self.reviewers.keys():
                    reviews += int(self.reviewers[old_name])
        return reviews

class WBGAN:
    # All this data is derived from the tables stored in the WP:WBGAN page database
    @classmethod
    def get_wbgan(cls, config, gan_conn):
        wbgan = {}
        with gan_conn.cursor() as cursor:
            sql = "select nominator, count(*) as GA_count from " + GA_config.strings['historical GA reviews table name'] + " where type = 'GAN' "
            sql += " and lower(outcome) in ('pass','passed','listed', 'promoted') group by nominator order by count(*) desc"
            GAN.log(gan_conn,"get_wbgan", None,"sql is " + sql)
            try:
                cursor.execute(sql)
            except pymysql.Error as e:
                GAN.notify_error("getting nominator data",sql,e)
            result = cursor.fetchall()
            for row in result: 
                wbgan[row[0]] = row[1]
        return wbgan
        #
        # Below is the code to retrieve this data from SDZeroBot.  That listing has the advantage of including very old GAs, but it does not include users with an
        # apostrophe, and doesn't include old successful nominations if they are delisted or now FAs
        #
        #database = "s54328__goodarticles_p" 
        #conn = pymysql.connections.Connection(user=config['client']['user'], password=config['client']['password'], database="s54328__goodarticles_p", host='tools.db.svc.eqiad.wmflabs')
        #with conn.cursor() as cursor:
        #    sql = "select nominator, count(*) as GA_count from nominators group by nominator order by count(*) desc"
        #    try:
        #        cursor.execute(sql)
        #    except pymysql.Error as e:
        #        GAN.notify_error("getting WBGAN data",sql,e)
        #    result = cursor.fetchall()
        #    for row in result: 
        #        wbgan[row[0]] = row[1]
        #return wbgan

    @classmethod
    def get_GA_count(cls, wbgan, user_name, name_changes): # returns the number of GAs for a given user.  Adds the number in the reviewing statistics to the number found for any alternate names.
        GAs = 0
        if user_name in wbgan.keys():
            GAs = int(wbgan[user_name])
        if user_name in name_changes.keys():
            if name_changes[user_name] in wbgan.keys():
                GAs += int(wbgan[name_changes[user_name]])
        if user_name in name_changes.values():
            old_names = [x for x in name_changes.keys() if name_changes[x] == user_name]
            for old_name in old_names:
                if old_name in wbgan.keys():
                    GAs += int(wbgan[old_name])
        return GAs

    @classmethod
    def get_one(cls, config, title): 
        database = "s54328__goodarticles_p" 
        conn = pymysql.connections.Connection(user=config['client']['user'], password=config['client']['password'], database="s54328__goodarticles_p", host='tools.db.svc.eqiad.wmflabs')
        sql = "select nominator, date as promotion_date from nominators where article = '" + title.replace("'","''") + "'"
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        records_found = 0
        try:
            records_found = cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("WBGAN.get_one",sql,e)
            return None
        if records_found > 1:
            GAN.log(
                conn,
                "WBGAN.get_one",
                title,
                "Found more than one WBGAN record for article title; returning None",
            )
            return None
        elif records_found == 0:
            return None
        else:
            result = cursor.fetchone()
            return result

    @classmethod
    def get_promotion_date(cls, config, title, promoted_near_date):
        wbgan_row = WBGAN.get_one(config, title)
        if wbgan_row is None:
            return None
        else:
            #print(title + " was promoted on " + str(promoted_near_date))
            wbgan_datetime = datetime.datetime.combine(wbgan_row['promotion_date'], datetime.datetime.min.time())
            #print("wbgan_datetime is " + str(wbgan_datetime) + "; promoted_near_date is " + str(promoted_near_date))
            if promoted_near_date > wbgan_datetime - datetime.timedelta(3) and promoted_near_date > wbgan_datetime + datetime.timedelta(3):
                #print("inside range")
                return wbgan_datetime
            else:
                #print("outside range")
                return None

class Active_nomination:

    @classmethod
    def get_titles(self, conn):
        titles = []
        sql = "select title from " + GA_config.strings['active nominations table name'] # Gets all the nominations that were active at the last run
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("getting active nominations",sql,e)
            return titles
        rows = list(cursor.fetchall())
        titles = [x['title'] for x in rows]
        return titles

    @classmethod
    def get_active_nominations_dict(cls, conn):
        """Fetch all active nominations once; return dict keyed by title."""
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        sql = (
            "select n.title, n.article_page_id, n.page, n.nomination_ts, n.nominator, n.status, n.reviewer, "
            "n.subtopic, n.note, n.snapshot_ts, n.review_started_ts, n.hold_ts, "
            "n.second_opinion_ts, ifnull(n.shortdesc,'') as shortdesc "
            "from " + GA_config.strings['active nominations table name'] + " n"
        )
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("getting active nominations (bulk)", sql, e)
            return {}

        rows = list(cursor.fetchall())
        out = {}
        for row in rows:
            t = row.get("title")
            if not t:
                continue
            # If duplicates exist, keep the first and log an error (should not happen).
            if t in out:
                report_message(
                    None,
                    BotMessage(
                        kind=MessageKind.EDITOR_ERROR,
                        scope=MessageScope.RUN,
                        short_text="Duplicate active nominations detected",
                        source="Active_nomination.get_active_nominations_dict",
                        title=t,
                        gan_error_text=f"More than one active nomination found for [[{t}]] (bulk fetch)\n",
                    ),
                )
                continue
            out[t] = row
        return out
    
    @classmethod
    def get_active_nomination(cls, conn, title): # Retrieve a row from the active nominations table
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        sql = "select n.title, n.article_page_id, n.page, n.nomination_ts, n.nominator, n.status, n.reviewer, n.subtopic, n.note, n.snapshot_ts, n.review_started_ts, n.hold_ts, n.second_opinion_ts, ifnull(n.shortdesc,'') as shortdesc from " + GA_config.strings['active nominations table name'] + " n "
        sql += " where n.title = '" + title.replace("'","''") + "'"
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("get_active_nomination",sql,e)
        if cursor.rowcount > 1:
            report_message(
                None,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.RUN,
                    short_text="Duplicate active nominations detected",
                    source="Active_nomination.get_active_nomination",
                    title=title,
                    gan_error_text=f"More than one active nomination found for [[{title}]]\n",
                ),
            )
            return None
        if cursor.rowcount == 0:
            return None
        row = cursor.fetchone()
        return row

    @classmethod
    def get_active_nomination_by_article_page_id(cls, conn, article_page_id):
        if article_page_id is None:
            return None

        cursor = conn.cursor(pymysql.cursors.DictCursor)
        sql = (
            "select n.title, n.article_page_id, n.page, n.nomination_ts, n.nominator, "
            "n.status, n.reviewer, n.subtopic, n.note, n.snapshot_ts, "
            "n.review_started_ts, n.hold_ts, n.second_opinion_ts, "
            "ifnull(n.shortdesc,'') as shortdesc "
            "from " + GA_config.strings['active nominations table name'] + " n "
            "where n.article_page_id = " + str(article_page_id)
        )
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("get_active_nomination_by_article_page_id", sql, e)
            return None

        if cursor.rowcount > 1:
            report_message(
                None,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.RUN,
                    short_text=f"Duplicate active nominations detected for article_page_id {article_page_id}",
                    source="Active_nomination.get_active_nomination_by_article_page_id",
                    gan_error_text=(
                        f"More than one active nomination found for article_page_id {article_page_id}\n"
                    ),
                ),
            )
            return None

        if cursor.rowcount == 0:
            return None

        return cursor.fetchone()

    @classmethod
    def update_active_nominations(cls, conn): # The active_nominations table should reflect the current state of the GA nominations.  This rebuilds it by summarizing the events in the nominations table.
        sql = "delete from " + GA_config.strings['active nominations table name']
        cursor = conn.cursor()
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("update_active_nominations","sql",e)
        sql = "insert into " + GA_config.strings['active nominations table name'] + " (title, article_page_id, page, nomination_ts, nominator, status, reviewer, subtopic, note, snapshot_ts, review_started_ts, hold_ts, second_opinion_ts, shortdesc) "
        sql += " select n.title, n.article_page_id, n.page, n.nomination_ts, n.nominator, n.status, n.reviewer, n.subtopic, n.note, n.snapshot_ts, n.review_started_ts, n.hold_ts, n.second_opinion_ts, n.shortdesc"
        sql += "  from " + GA_config.strings['nominations table name'] + " n inner join (select title, page, max(snapshot_ts) as max_snapshot_ts from " + GA_config.strings['nominations table name'] + " group by title, page) nm"
        sql += "    on n.title = nm.title and n.page = nm.page and n.snapshot_ts = nm.max_snapshot_ts"
        sql += "    where n.status not in ('P','F','X')"
        #GAN.log(conn,"update_active_nominations","N/A",sql)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("update_active_nominations",sql,e)
        conn.commit()
        return(cursor.rowcount)

class GAN:

    fast_parse_used = 0
    fast_parse_fallback = 0

    @classmethod
    def normalize_template_name(cls, name):
        return str(name).strip().replace('_', ' ').lower()

    @classmethod
    def offset_after_leading_templates(cls, page_text, allowed_templates):
        allowed = {GAN.normalize_template_name(t) for t in allowed_templates}
        code = mwparserfromhell.parse(page_text)
        offset = 0
        for node in code.nodes:
            # Allow whitespace-only text
            if isinstance(node, Text) and node.value.strip() == "":
                offset += len(node)
                continue
            # Allow comments
            if isinstance(node, Comment):
                offset += len(node)
                continue
            # Allowed template
            if isinstance(node, Template):
                name = GAN.normalize_template_name(node.name)
                if name in allowed:
                    offset += len(node)
                    continue
                else:
                    break
            # Anything else stops the scan
            break
        return offset

    @classmethod
    def get_hatnote_templates(cls, max_depth=2):
        site = get_enwiki_site()
        site.login()
        root = pywikibot.Category(site, "Category:Hatnote templates")
        seen_cats = set()
        templates = set()
        # stack entries are (Category, depth)
        stack = [(root, 0)]
        while stack:
            cat, depth = stack.pop()
            if cat.title() in seen_cats:
                continue
            seen_cats.add(cat.title())
            #print(f"Scanning {cat.title()} at depth {depth}")
            # Collect templates in this category
            for page in cat.articles(namespaces=[10]):
                templates.add(page.title(with_ns=False))
            # Only recurse if under depth limit
            if depth < max_depth:
                for subcat in cat.subcategories():
                    stack.append((subcat, depth + 1))
        return sorted(templates)

    @classmethod
    def get_link_redirect_target(cls, conn, link):
        """
        Tri-state redirect lookup.

        Returns:
            - pywikibot.Page object: link is a redirect and target was resolved
            - False: link definitely is not a redirect, or page does not exist
            - None: operational failure while checking (API/Server/Pywikibot error)

        This lets callers distinguish ordinary negative results from transient
        operational failures.
        """
        GAN.log(conn, "get_link_redirect_target", link, "Called get_link_redirect_target")
        site = get_enwiki_site()
        page = pywikibot.Page(site, link)

        try:
            if page.exists():
                try:
                    page.get()
                    return False   # page exists and is not a redirect
                except pywikibot.exceptions.IsRedirectPageError:
                    redir_target = page.getRedirectTarget()
                    return redir_target
                except pywikibot.exceptions.ServerError as e:
                    GAN.report_operational_issue(
                        conn,
                        "get_link_redirect_target:exceptions",
                        link,
                        "Transient ServerError in getting page " + page.title() + ": " + str(e),
                    )
                    return None
            else:
                return False       # page does not exist
        except pywikibot.exceptions.Error as e:
            GAN.report_operational_issue(
                conn,
                "get_link_redirect_target:exceptions",
                link,
                "Pywikibot exception in getting page " + page.title() + ": " + str(e),
            )
            return None

    @classmethod
    def write_backlog_by_sort_order(cls, gan_conn, all_noms, sort_order):
        backlog_noms = sorted(all_noms, key=operator.attrgetter(sort_order), reverse=False)
        work_list = []
        nominators_represented = [] # Each nominator can only have one in the backlog list
        nominators_receiving_reviews = [] # Tracks nominators who have a nomination under review
        for n in backlog_noms:
            if n.status != '':
                if n not in nominators_receiving_reviews:
                    nominators_receiving_reviews.append(n.nominator)
        for n in backlog_noms:
            if n.nominator not in nominators_represented and n.nominator not in nominators_receiving_reviews:
                work_list.append(n)
                nominators_represented.append(n.nominator)
            if len(work_list) >= 10:
                break
        first_list = ['[[Wikipedia:Good article nominations#'+ x.subtopic + '|' + x.title + ']]' for x in work_list[:5]]
        second_list = ['[[Wikipedia:Good article nominations#'+ x.subtopic + '|' + x.title + ']]' for x in work_list[5:]]
        comment_start = "\n<!-- If you clear an item from backlog and want to update the list before the bot next runs, here are the next 5 oldest nominations:\n&bull; "
        comment_end = "-->"
        site = get_enwiki_site()
        backlog_by_sort_order_page = pywikibot.Page(site,GA_config.strings['GAN backlog by sort order'])
        backlog_by_sort_order_page.text = '\n&bull; '.join(first_list) + comment_start + '\n&bull; '.join(second_list) + comment_end
        try:
            save_page(backlog_by_sort_order_page, "Updating high priority backlog")
        except Exception as e:
            GAN.report_operational_issue(
                gan_conn,
                "GAN.write_backlog_by_sort_order",
                GA_config.strings['GAN backlog by sort order'],
                f"Error saving backlog-by-sort-order page: {type(e).__name__}: {e}",
            )

    @classmethod
    def parse_article_history_actions(cls, article_history_text, actions):
        ah_actions = []
        for a in actions:
            one_action = {}
            a_date_str = 'null'
            a_link_str = 'null'
            a_result_str = 'null'
            a_oldid_str = 'null'
            a_ = re.search(a + "\s*=\s*[^\|]*",article_history_text)[0] # a_ contains 'action1       = GAx\n'
            l = re.search(a + "\s*=\s*", a_) # l contains 'action1     = '
            r = a_[l.span()[1]:] # r contains 'GAx\n'
            type = ""
            if r[2:3] in ['n','N','c','C']:
                type = "GAN"
            elif r[2:3] in ['r','R']:
                type = "GAR"
            elif r[2:3] in ['a','A']:
                type = "DGA"
            one_action['type'] = type
            a_date   = re.search(a + "date\s*=\s*[^\|]*",article_history_text)
            if a_date is not None:
                a_date = a_date[0]
                l = re.search(a + "date\s*=\s*", a_date)
                a_raw_date_str = a_date[l.span()[1]:].strip()
                try:
                    a_date_ts = parse(a_raw_date_str.replace("(UTC)","").replace("(UTC","").strip())
                    one_action['date'] = a_date_ts
                    a_date_str = "'" + a_date_ts.strftime("%Y-%m-%d %H:%M:%S") + "'"
                except ValueError as e:
                    continue
                #print("a_date_str is " + a_date_str)
            a_link   = re.search(a + "link\s*=\s*[^\|]*",article_history_text)
            if a_link is not None:
                a_link = a_link[0]
                l = re.search(a + "link\s*=\s*", a_link)
                a_link_str = "'" + a_link[l.span()[1]:].strip().replace("'","''") + "'"
                one_action['link'] = a_link[l.span()[1]:].replace("_"," ").strip()
                #print("a_link_str is " + a_link_str)
            a_result = re.search(a + "result\s*=\s*[^\|]*",article_history_text)
            if a_result is not None:
                a_result = a_result[0]
                l = re.search(a + "result\s*=\s*", a_result)
                a_result_str = "'" + a_result[l.span()[1]:].strip().replace("'","''") + "'"
                one_action['result'] = a_result[l.span()[1]:].strip()
                #print("a_result_str is " + a_result_str)
            a_oldid  = re.search(a + "oldid\s*=\s*[^\|]*",article_history_text)
            if a_oldid is not None:
                a_oldid = a_oldid[0]
                l = re.search(a + "oldid\s*=\s*", a_oldid)
                a_oldid_str =  a_oldid[l.span()[1]:].strip()
                one_action['oldid'] = a_oldid_str
                if a_oldid_str == "":
                    a_oldid_str = "null"
            ah_actions.append(one_action)
        return(ah_actions)

    @classmethod
    def get_article_history_actions(cls, article_history_text):
        matches = re.findall("[Aa]ction\d*\s*=\s*[gG][aA][NnRCcr]",article_history_text)
        if matches is None:
            return(None)
        actions = []
        for m in matches:
            ms = re.search("[Aa]ction[\d]*",m).span()
            actions.append(m[ms[0]:ms[1]])
        return(actions)

    @classmethod
    def get_article_history_template(cls, article_text):
        #print("Calling get_article_history_template")
        ah_re = re.search("{{[aA]rticle\s?[hH]istory",article_text)
        #print("matching string is " + str(ah_re))
        if ah_re is None:
            return(None)
        ah_start = ah_re.span()[0]
        ah_text = article_text[ah_start:] # Strips everything before the template
        ah_text = (GAN.find_enclosed_string(ah_text))[0] # This means ah_text has the article history template text and nothing else
        ah_text = ah_text[2:-2] # Strip the braces
        ah_text = ah_text.strip()
        return(ah_text)

    @classmethod
    def is_redirect(cls, page):
        try:
            test = page.get()
        except pywikibot.exceptions.IsRedirectPageError as e:
            return(True)
        return(False)

    @classmethod
    def log(cls, conn, source, title, message, fatal=False):
        """
        Minimal runtime logger.

        Transitional design:
        - preserves the existing call signature, including unused conn
        - no longer writes to the audit table
        - writes only selected messages to stdout, based on GA_config settings

        Policy:
        - QUIET: only always-on sources
        - NORMAL: always-on sources plus explicitly enabled debug sources
        - DEBUG: all sources
        """
        del conn  # retained only for backward-compatible call signature

        source = str(source) if source is not None else "N/A"
        title = "" if title is None else str(title)[:200]
        message = "" if message is None else str(message)[:1000]

        mode = getattr(GA_config, "runtime_log_mode", "QUIET")
        always_sources = getattr(GA_config, "runtime_log_always_sources", set())
        debug_sources = getattr(GA_config, "runtime_debug_sources", set())

        emit = False
        if mode == "DEBUG":
            emit = True
        elif mode == "NORMAL":
            emit = (source in always_sources) or (source in debug_sources)
        else:  # QUIET and any unknown value
            emit = (source in always_sources)

        if emit:
            ts = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
            if title:
                print(f"[LOG {ts}] {source} | {title} | {message}", flush=True)
            else:
                print(f"[LOG {ts}] {source} | {message}", flush=True)

        if fatal:
            exit()
        return None  

    @classmethod
    def old_wiki2datetime(cls, wikistamp):
        time, date = wikistamp.split(', ')
        hour, minute = time.split(':')
        day, month, year, UTC = date.split(' ')
        month = GAN.monthConvert(month)
        dtVals = [int(year), int(month), int(day), int(hour), int(minute)]
        dt = datetime.datetime(*dtVals)
        return(dt)

    @classmethod
    def wiki2datetime(cls, wikistamp):
        cleaned = wikistamp.replace('(UTC)', '').strip()
        dt = parser.parse(
            cleaned,
            dayfirst=True,
            fuzzy=True
        )
        return(dt)

    @classmethod
    def monthConvert(cls, name):
          '''
          Takes in either the name of the month or the number of the month and returns
          the opposite. An input of str(July) would return int(7) while an input of
          int(6) would return str(June).
          Takes:   int OR string
          Returns: string OR int
          '''
          if type(name) is str:
              if name == "January": return 1
              elif name == "February": return 2
              elif name == "March": return 3
              elif name == "April": return 4
              elif name == "May": return 5
              elif name == "June": return 6
              elif name == "July": return 7
              elif name == "August": return 8
              elif name == "September": return 9
              elif name == "October": return 10
              elif name == "November": return 11
              elif name == "December": return 12
              else: raise ValueError
          elif type(name) is int:
              if name == 1:return('January')
              elif name == 2:return('February')
              elif name == 3:return('March')
              elif name == 4:return('April')
              elif name == 5:return('May')
              elif name == 6:return('June')
              elif name == 7:return('July')
              elif name == 8:return('August')
              elif name == 9:return('September')
              elif name == 10:return('October')
              elif name == 11: return('November')
              elif name == 12: return('December')
              else: raise ValueError

    @classmethod
    def check_params(cls, params, title, nomination_msgs=None):
        param_errors = []

        if params['page'] is None:
            # Keep recovery behavior, but page-specific reporting now happens
            # earlier in _interpret_ga_nominee_params().
            params['page'] = '0'

        if params['nominator'] is None:
            param_errors.append("invalid nominator parameter")
            params['nominator'] = 'Example'

        if params['status'] is None or params['status'] not in ['','2','H','R']:
            # Keep recovery behavior, but status-specific reporting now happens
            # earlier in _interpret_ga_nominee_params().
            params['status'] = 'R'

        if len(param_errors) > 0:
            malformed_details = '; '.join(param_errors)

            report_message(
                None,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.NOMINATION,
                    short_text=f"Malformed nomination: {malformed_details}",
                    source="GAN.check_params",
                    title=title,
                    nomination_msgs=nomination_msgs,
                    gan_error_text=f"\nMalformed nomination for [[{title}]]: {malformed_details}",
                ),
            )

        return param_errors

    @classmethod
    def _extract_template(cls, text, regex):
        """
        Find a template by regex in text and return the full '{{...}}' string, or None.
        regex should match the opening '{{TemplateName' portion.
        """
        m = re.search(regex, text, flags=re.IGNORECASE)
        if m is None:
            return None
        start = m.span()[0]
        return cls.find_enclosed_string(text[start:])[0]

    @classmethod
    def _parse_template_params_defaultdict(cls, template_text):
        """
        Return params as defaultdict(list) from template_text like '{{Name|a=b|c}}'
        using fast-parse when safe, otherwise mwparserfromhell.
        """
        mwp_params = defaultdict(list)

        inner = template_text.strip()
        if inner.startswith("{{"):
            inner = inner[2:]
        if inner.endswith("}}"):
            inner = inner[:-2]

        if "|" in inner:
            _, body = inner.split("|", 1)
        else:
            body = ""

        body_l = body.lower()
        use_fast = (
            "<!--" not in body and
            "<nowiki" not in body_l and
            "<pre" not in body_l and
            "<code" not in body_l and
            "<ref" not in body_l and
            "<math" not in body_l
        )

        fast_params = cls._fast_parse_template_params(body) if use_fast else None

        if fast_params is not None:
            GAN.fast_parse_used += 1
            for k, v in fast_params.items():
                mwp_params[str(k).strip().lower()].append(str(v).strip())
        else:
            GAN.fast_parse_fallback += 1
            wikicode = mwparserfromhell.parse(template_text)
            template = wikicode.filter_templates()[0]
            for p in template.params:
                mwp_params[str(p.name).strip().lower()].append(str(p.value).strip())

        return mwp_params

    @classmethod
    def _fast_parse_template_params(cls, template_body):
        """
        Fast parse of template params by splitting on TOP-LEVEL pipes only.
        Safe with wikilinks ([[..|..]]) and nested templates ({{..|..}}),
        because we track bracket/brace depth.
        Returns dict of params (keys lowercased).
        """
        parts = []
        buf = []
        brace = 0   # {{ }}
        bracket = 0 # [[ ]]
        i = 0
        n = len(template_body)

        while i < n:
            ch = template_body[i]

            # Track template nesting
            if template_body.startswith("{{", i):
                brace += 1
                buf.append("{{")
                i += 2
                continue
            if template_body.startswith("}}", i) and brace > 0:
                brace -= 1
                buf.append("}}")
                i += 2
                continue

            # Track wikilink nesting
            if template_body.startswith("[[", i):
                bracket += 1
                buf.append("[[")
                i += 2
                continue
            if template_body.startswith("]]", i) and bracket > 0:
                bracket -= 1
                buf.append("]]")
                i += 2
                continue

            # Split only on top-level pipes
            if ch == "|" and brace == 0 and bracket == 0:
                parts.append("".join(buf))
                buf = []
                i += 1
                continue

            buf.append(ch)
            i += 1

        # If we ended inside a template/link, the fast parse is unsafe; let caller fall back.
        if brace != 0 or bracket != 0:
            return None
        parts.append("".join(buf))

        params = {}
        positional_index = 1
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if "=" in part:
                k, v = part.split("=", 1)
                params[k.strip().lower()] = v.strip()
            else:
                params[str(positional_index)] = part
                positional_index += 1

        return params

    @classmethod
    def _extract_ga_nominee_template_text(cls, article_text):
        """
        Return the full GA nominee template text ('{{GA nominee ...}}') from article_text, or None.
        """
        gan_re = re.search(r'\{\{[\s_]*(?:(?:good[\s_]+article)|(?:ga))[\s_]*nominee\b', article_text, flags=re.IGNORECASE)
        if gan_re is None:
            return None
        gan_start = gan_re.span()[0]
        gan_tail = article_text[gan_start:]  # strip everything before the template
        enclosed = cls.find_enclosed_string(gan_tail)
        return enclosed[0] if enclosed else None

    @classmethod
    def _parse_template_to_mwp_params(cls, template_text):
        """
        Parse a template string like '{{GA nominee|page=1|status=...}}' into
        mwp_params: defaultdict(list) mapping lowercased param names -> list of values.
        Uses the existing fast-parse when safe; otherwise falls back to mwparserfromhell.
        """
        mwp_params = defaultdict(list)

        inner = template_text.strip()
        if inner.startswith("{{"):
            inner = inner[2:]
        if inner.endswith("}}"):
            inner = inner[:-2]

        # Split off template name; keep body
        if "|" in inner:
            _, body = inner.split("|", 1)
        else:
            body = ""

        body_l = body.lower()
        use_fast = (
            "<!--" not in body and
            "<nowiki" not in body_l and
            "<pre" not in body_l and
            "<code" not in body_l and
            "<ref" not in body_l and
            "<math" not in body_l
        )

        fast_params = cls._fast_parse_template_params(body) if use_fast else None

        if fast_params is not None:
            cls.fast_parse_used += 1
            for k, v in fast_params.items():
                name = str(k).strip().lower()
                value = str(v).strip()
                mwp_params[name].append(value)
        else:
            cls.fast_parse_fallback += 1
            wikicode = mwparserfromhell.parse(template_text)
            template = wikicode.filter_templates()[0]
            for p in template.params:
                name = str(p.name).strip().lower()
                value = str(p.value).strip()
                mwp_params[name].append(value)

        return mwp_params

    @classmethod
    def _interpret_ga_nominee_params(
        cls,
        mwp_params,
        title,
        page_for_errors,
        nomination_msgs=None,
        prof=None,
    ):
        """
        Interpret mwp_params from the GA nominee template into the params dict used by the bot.
        Returns dict or None on fatal parse errors (matches current get_params behavior).
        """
        def first_param(key, default=None):
            vals = mwp_params.get(key)
            if not vals:
                return default
            return vals[0]

        def first_param_int(key):
            val = first_param(key, default=None)
            if val is None:
                return (None, "missing")
            m = re.search(r'\d+', str(val))
            if m:
                return (m.group(0), None)
            return (None, "invalid")

        # Defaults
        timestamp = None
        status = ''
        user_nom = None
        page = None
        note = ''
        subtopic = 'Miscellaneous'
        shortdesc = ''
        reviewer = ''

        page, page_error = first_param_int('page')
        page_label = page if page is not None else page_for_errors

        if page_error == "missing":
            report_message(
                None,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.NOMINATION,
                    short_text="GA nomination template has no page parameter",
                    source="GAN._interpret_ga_nominee_params",
                    title=title,
                    page_no=page_label,
                    gan_error_text=(
                        f"[[{title}]] / {page_label} has no page parameter in the GA nomination template\n"
                    ),
                    nomination_msgs=nomination_msgs,
                ),
            )
        elif page_error == "invalid":
            report_message(
                None,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.NOMINATION,
                    short_text="GA nomination template has invalid page parameter",
                    source="GAN._interpret_ga_nominee_params",
                    title=title,
                    page_no=page_label,
                    gan_error_text=(
                        f"[[{title}]] / {page_label} has an invalid page parameter in the GA nomination template\n"
                    ),
                    nomination_msgs=nomination_msgs,
                ),
            )

        # status (validate with awareness of whether the review page exists)
        review_page_exists = False
        if page is not None:
            site = get_enwiki_site()
            review_page = pywikibot.Page(site, f"Talk:{title}/GA{page}")
            try:
                t0 = time.perf_counter()
                review_page_exists = review_page.exists()
                if prof is not None:
                    prof.add("params_review_page_exists", time.perf_counter() - t0, title=title)
            except (pywikibot.exceptions.ServerError, pywikibot.exceptions.APIError, pywikibot.exceptions.Error):
                review_page_exists = False

        status_string = first_param('status', default=None)
        status_map = {
            'onreview': 'R', 'review': 'R', 'on review': 'R',
            'onhold': 'H', 'hold': 'H', 'on hold': 'H',
            '2ndopinion': '2', '2nd opinion': '2',
        }

        if status_string is None:
            if review_page_exists:
                report_message(
                    None,
                    BotMessage(
                        kind=MessageKind.EDITOR_ERROR,
                        scope=MessageScope.NOMINATION,
                        short_text="GA nomination template has no status parameter while the review page exists",
                        source="GAN._interpret_ga_nominee_params",
                        title=title,
                        page_no=page_label,
                        gan_error_text=(
                            f"[[{title}]] / {page_label} has no status parameter in the GA nomination template "
                            f"while the review page exists\n"
                        ),
                        nomination_msgs=nomination_msgs,
                    ),
                )
            status = None
        else:
            s = status_string.strip().lower()
            if s == '':
                # Blank status with an existing review page is usually part of the
                # normal workflow: the review page is created first, then the bot
                # updates the nominee template status to onreview and transcludes
                # the review. Do not report this as a GAN error.
                status = ''
            else:
                mapped_status = status_map.get(s)
                if mapped_status is None:
                    if review_page_exists:
                        report_message(
                            None,
                            BotMessage(
                                kind=MessageKind.EDITOR_ERROR,
                                scope=MessageScope.NOMINATION,
                                short_text=f"GA nomination template has invalid status parameter while the review page exists: {status_string}",
                                source="GAN._interpret_ga_nominee_params",
                                title=title,
                                page_no=page_label,
                                gan_error_text=(
                                    f"[[{title}]] / {page_label} has an invalid status parameter in the GA nomination template "
                                    f"while the review page exists: {status_string}\n"
                                ),
                                nomination_msgs=nomination_msgs,
                            ),
                        )
                    else:
                        report_message(
                            None,
                            BotMessage(
                                kind=MessageKind.EDITOR_ERROR,
                                scope=MessageScope.NOMINATION,
                                short_text=f"GA nomination template has invalid status parameter: {status_string}",
                                source="GAN._interpret_ga_nominee_params",
                                title=title,
                                page_no=page_label,
                                gan_error_text=(
                                    f"[[{title}]] / {page_label} has an invalid status parameter in the GA nomination template: "
                                    f"{status_string}\n"
                                ),
                                nomination_msgs=nomination_msgs,
                            ),
                        )
                    status = None
                else:
                    if not review_page_exists and mapped_status != '':
                        report_message(
                            None,
                            BotMessage(
                                kind=MessageKind.EDITOR_ERROR,
                                scope=MessageScope.NOMINATION,
                                short_text=f"GA nomination template has status set to {status_string} while no review page exists",
                                source="GAN._interpret_ga_nominee_params",
                                title=title,
                                page_no=page_label,
                                gan_error_text=(
                                    f"[[{title}]] / {page_label} has status set to {status_string} in the GA nomination template "
                                    f"while no review page exists\n"
                                ),
                                nomination_msgs=nomination_msgs,
                            ),
                        )
                    status = mapped_status

        # nominator
        user_text = first_param('nominator', default=None)
        user_nom = Nom.extract_user_name_from_wikitext(user_text)
        if user_nom is None:
            user_nom = 'No user page link found'
        else:
            user_nom = Nom.canonicalize_username(user_nom)

        # note/subtopic/shortdesc (keep defaults if missing)
        # note/subtopic/shortdesc
        note = first_param('note', default=note)
        subtopic = first_param('subtopic', default=None)
        shortdesc = first_param('shortdesc', default=shortdesc)

        if subtopic is None or str(subtopic).strip() == '':
            report_message(
                None,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.NOMINATION,
                    short_text="GA nomination template has no subtopic parameter",
                    source="GAN._interpret_ga_nominee_params",
                    title=title,
                    page_no=page_label,
                    nomination_msgs=nomination_msgs,
                    gan_error_text=(
                        f"[[{title}]] / {page_label} has no subtopic parameter in the GA nomination template\n"
                    ),
                ),
            )
            subtopic = 'Miscellaneous'
        else:
            subtopic_clean = str(subtopic).strip()
            if subtopic_clean.lower() not in Subtopic.subtopic_var_dict:
                report_message(
                    None,
                    BotMessage(
                        kind=MessageKind.EDITOR_ERROR,
                        scope=MessageScope.NOMINATION,
                        short_text=f"GA nomination template has invalid subtopic parameter: {subtopic_clean}",
                        source="GAN._interpret_ga_nominee_params",
                        title=title,
                        page_no=page_label,
                        nomination_msgs=nomination_msgs,
                        gan_error_text=(
                            f"[[{title}]] / {page_label} has an invalid subtopic parameter "
                            f"in the GA nomination template: {subtopic_clean}\n"
                        ),
                    ),
                )
                subtopic = 'Miscellaneous'
            else:
                subtopic = subtopic_clean

        # Guard against overlong free-text fields early, so these become
        # editor-facing nomination/template problems rather than recurring
        # database-save failures.
        NOTE_DB_MAXLEN = 1000        # adjust if DB schema uses a different length
        SHORTDESC_DB_MAXLEN = 200   # adjust if DB schema uses a different length

        if note is None:
            note = ''
        if shortdesc is None:
            shortdesc = ''

        if len(note) > NOTE_DB_MAXLEN:
            report_message(
                None,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.NOMINATION,
                    short_text="GA nomination template note parameter is too long",
                    source="GAN._interpret_ga_nominee_params",
                    title=title,
                    page_no=page_label,
                    nomination_msgs=nomination_msgs,
                    gan_error_text=(
                        f"[[{title}]] / {page_label} has a note parameter in the GA nomination template "
                        f"that is longer than {NOTE_DB_MAXLEN} characters\n"
                    ),
                ),
            )
            note = note[:NOTE_DB_MAXLEN]

        if len(shortdesc) > SHORTDESC_DB_MAXLEN:
            report_message(
                None,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.NOMINATION,
                    short_text="GA nomination template shortdesc parameter is too long",
                    source="GAN._interpret_ga_nominee_params",
                    title=title,
                    page_no=page_label,
                    nomination_msgs=nomination_msgs,
                    gan_error_text=(
                        f"[[{title}]] / {page_label} has a shortdesc parameter in the GA nomination template "
                        f"that is longer than {SHORTDESC_DB_MAXLEN} characters\n"
                    ),
                ),
            )
            shortdesc = shortdesc[:SHORTDESC_DB_MAXLEN]

        # reviewer (if present)
        reviewer = first_param('reviewer', default=reviewer)

        # timestamp is positional param '1' (your exact current logic)
        tm_text = first_param('1', default=None)
        if tm_text is not None:
            try:
                timestamp = cls.wiki2datetime(tm_text)
            except Exception:
                report_message(
                    None,
                    BotMessage(
                        kind=MessageKind.EDITOR_ERROR,
                        scope=MessageScope.NOMINATION,
                        short_text="Could not parse nomination timestamp",
                        source="GAN._interpret_ga_nominee_params",
                        title=title,
                        gan_error_text='\nCould not parse timestamp for ' + title,
                        nomination_msgs=nomination_msgs,
                    ),
                )
                return None
        else:
            report_message(
                None,
                BotMessage(
                    kind=MessageKind.EDITOR_ERROR,
                    scope=MessageScope.NOMINATION,
                    short_text="GA nomination template has no timestamp parameter",
                    source="GAN._interpret_ga_nominee_params",
                    title=title,
                    page_no=page,
                    gan_error_text=f"[[{title}]] / {page} has no timestamp parameter in the GA nomination template\n",
                    nomination_msgs=nomination_msgs,
                ),
            )

        return {
            'timestamp': timestamp,
            'status': status if status is not None else '',
            'nominator': user_nom,
            'page': page,
            'note': note,
            'subtopic': subtopic,
            'shortdesc': shortdesc,
            'reviewer': reviewer,
        }

    @classmethod
    def get_params(cls, conn, article, article_text=None, nomination_msgs=None, prof=None): # Get the GA params for a nomination
        GAN.log(conn,"get_params",article.title(), "Called get_params")
        #print("Calling get_GA_params with article " + article.title())
        # If caller already fetched the wikitext, reuse it (single snapshot)
        if article_text is None:
            try:
                article_text = article.text
            except pywikibot.exceptions.ServerError as e:
                GAN.report_operational_issue(
                    conn,
                    "get_params:exceptions",
                    article.title(),
                    "Transient ServerError when trying to read article text: " + str(e),
                )
                return None
        title = article.title()[5:]
        GAN_text = cls._extract_ga_nominee_template_text(article_text)
        if GAN_text is None:
            return None
        mwp_params = cls._parse_template_to_mwp_params(GAN_text)
        return cls._interpret_ga_nominee_params(
            mwp_params,
            title,
            page_for_errors="N/A",
            nomination_msgs=nomination_msgs,
            prof=prof,
        )

    @classmethod
    def get_failed_params(cls, article, offset):
        text = article.text[offset:]
        tpl = cls._extract_template(text, r"\{\{\s*Failed\s*GA\b")
        if tpl is None:
            return None
        return cls._parse_template_params_defaultdict(tpl)

    @classmethod
    def get_delisted_params(cls, article, offset):
        text = article.text[offset:]
        tpl = cls._extract_template(text, r"\{\{\s*Delisted\s*GA\b")
        if tpl is None:
            return None
        return cls._parse_template_params_defaultdict(tpl)
    
    @classmethod
    def move_miscellaneous_to_end(cls,topic_list):
        new_list = []
        misc_found = False
        for i in topic_list:
            if i != 'Miscellaneous':
                new_list.append(i)
            else:
                misc_found = True
        if misc_found:
            new_list.append('Miscellaneous')
        return(new_list)

    @classmethod
    def GAN_page_top_text(cls, target):
        top_text = ["{{Short description|Wikipedia page for submissions and discussions on Good article distinction candidates}}"]
        top_text.append("<noinclude>{{pp-semi-indef}}{{pp-move-indef}}</noinclude>")
        top_text.append("<!-- Putting categories and inter language links here to avoid confusion from people adding to the bottom of last articles section. -->")
        top_text.append("[[Category:WikiProject Good articles|Good article nominations]]")
        top_text.append("[[Category:Non-talk pages that are automatically signed]]")
        top_text.append("<!-- [[Category:Articles needing attention]] -->")
        top_text.append("{{User:Dispenser/Checklinks/config|interval=fortnightly|generator=all|convert=None|namespaces=0}}")
        top_text.append("<!-- End of categories and interwikis-->")
        top_text.append("{{/guidelines}}")
        top_text.append("")
        top_text.append("={{anchor|NomsByTopic}}Nominations=")
        top_text.append("[[File:GA candidate.svg|40px|left|Good article nominations]]")
        top_text.append("<div style=\"font-size: 20px; text-align: center;\">Alternative lists of articles awaiting review</div>")
        top_text.append("<div style=\"font-size: 16px; text-align: center;\">[[User:SDZeroBot/GAN sorting|Sortable list annotated with more detailed topic information]]</div>")
        top_text.append("<div style=\"font-size: 16px; text-align: center;\">[[User:ChristieBot/SortableGANoms|List allowing sorting by nominator, review count, and other fields]]</div>")
        top_text.append("")
        top_text.append("To add good article nominations to this page, please see the [[Wikipedia:Good article nominations/Instructions|instructions]].")
        top_text.append("")
        top_text.append("Note: For guidance in locating and [[Wikipedia:Citing sources|citing sources]] for articles, please see [[Wikipedia:Identifying reliable sources]]. For guidance in locating and citing sources for medicine and psychology-related articles, see [[Wikipedia:Identifying reliable sources (medicine)]]. For guidance in locating and citing sources for science and math-related articles, please see [[Wikipedia:Scientific citation guidelines]].")
        top_text.append("__NOTOC__")
        top_text.append("<!-- NOMINATION CATEGORIES BEGIN HERE -->")
        top_text.append("<!-- EVERYTHING BELOW THIS COMMENT IS UPDATED AUTOMATICALLY BY A BOT -->")
        top_text.append("")
        return("\n".join(top_text))

    @classmethod
    def GAN_page_bottom_text(cls):
        bottom_text= ["<!-- EVERYTHING ABOVE THIS COMMENT IS UPDATED AUTOMATICALLY BY A BOT -->"]
        bottom_text.append("{{-}}<!-- For proper page length when Misc is empty -->")
        bottom_text.append("{{Wikipedia:Good article nominations/Topic lists}}")
        bottom_text.append("{{Wikipedia community}}")
        bottom_text.append("<!-- NOMINATION CATEGORIES END HERE -->")
        return("\n".join(bottom_text))

    @classmethod
    def notify_error(cls, location, command, error, fatal=False):
        # Full technical detail goes to the runtime log (.out / .err on Toolforge),
        # not to the on-wiki bug page.
        print(
            f"[BUG_NOTIFY] location={location} | command={command} | "
            f"error={type(error).__name__}: {error}",
            flush=True,
        )

        report_message(
            None,
            BotMessage(
                kind=MessageKind.BOT_ERROR,
                scope=MessageScope.RUN,
                short_text=f"Internal error in {location}",
                source=location,
                exception_text=(
                    f"command={command}\n"
                    f"{type(error).__name__}: {error}"
                ),
            ),
        )

        if fatal:
            exit()

    @classmethod
    def _normalize_page_text(cls, text):
        """
        Normalize page text for comparison so we do not save when the only
        differences are trailing whitespace / missing final newline.
        """
        if text is None:
            return ""
        return text.rstrip() + "\n" if text.rstrip() != "" else ""

    @classmethod
    def clear_errors(cls):
        """
        Intentionally a no-op.

        The old behavior cleared the on-wiki GAN errors page at the start of the
        run, which caused an unnecessary intermediate edit and page-history noise.
        The final page state is now handled entirely by write_errors_page().
        """
        return None

    @classmethod
    def write_errors_page(cls, error_page_text):
        """
        Write the GAN errors page only if the final desired text differs from the
        current on-wiki text.

        If there are no current editor-facing GAN errors, write a normal-state
        message instead of leaving the page blank.
        """
        site = get_enwiki_site()
        page = pywikibot.Page(site, GA_config.strings['GAN errors page'])

        if error_page_text == '':
            desired_text = "No current GAN errors."
        else:
            desired_text = error_page_text

        current_text = ""
        try:
            current_text = page.text
        except Exception as e:
            print(
                f"[ERROR_PAGE] Failed to read GAN errors page "
                f"{GA_config.strings['GAN errors page']}: "
                f"{type(e).__name__}: {e}",
                flush=True,
            )
            current_text = ""

        if cls._normalize_page_text(current_text) != cls._normalize_page_text(desired_text):
            page.text = desired_text
            try:
                summary = "Clear errors page" if desired_text == "No current GAN errors." else "Updating list of GAN errors"
                save_page(page, summary)
            except Exception as e:
                print(
                    f"[ERROR_PAGE] Failed to save GAN errors page "
                    f"{GA_config.strings['GAN errors page']}: "
                    f"{type(e).__name__}: {e}",
                    flush=True,
                )

        return None

    @classmethod
    def write_bugs_page(cls, bug_page_text):
        """
        Write the bug page only if the final desired text differs from the
        current on-wiki text.

        If there are no current bug messages, write a normal-state message instead
        of leaving the page blank.
        """
        site = get_enwiki_site()
        page = pywikibot.Page(site, GA_config.strings['GAN bugs page'])

        if bug_page_text is None or bug_page_text == "":
            desired_text = "No current ChristieBot bug messages."
        else:
            desired_text = bug_page_text

        current_text = ""
        try:
            current_text = page.text
        except Exception as e:
            print(
                f"[BUG_PAGE] Failed to read bug page "
                f"{GA_config.strings['GAN bugs page']}: "
                f"{type(e).__name__}: {e}",
                flush=True,
            )
            current_text = ""

        if cls._normalize_page_text(current_text) != cls._normalize_page_text(desired_text):
            page.text = desired_text
            try:
                summary = "Clear bugs page" if desired_text == "No current ChristieBot bug messages." else "Updating list of ChristieBot bug messages"
                save_page(page, summary)
            except Exception as e:
                print(
                    f"[BUG_PAGE] Failed to save bug page "
                    f"{GA_config.strings['GAN bugs page']}: "
                    f"{type(e).__name__}: {e}",
                    flush=True,
                )

        return None

    @classmethod
    def clear_bugs(cls):
        """
        Clear the bug page, but only if it is not already blank.
        """
        return cls.write_bugs_page("")

    @classmethod
    def write_operational_status(cls, status_text):
        """
        Write the operational status page only if its content has changed.

        This page is intended to contain one or two short sentences describing
        the bot's current operational state, so that it can be transcluded onto
        other pages such as the main ChristieBot user page.
        """
        site = get_enwiki_site()
        page = pywikibot.Page(site, GA_config.strings['GAN operational status page'])

        desired_text = status_text if status_text is not None else ""
        current_text = ""
        try:
            current_text = page.text
        except Exception as e:
            print(
                f"[OPSTATUS] Failed to read operational status page "
                f"{GA_config.strings['GAN operational status page']}: "
                f"{type(e).__name__}: {e}",
                flush=True,
            )
            current_text = ""

        if cls._normalize_page_text(current_text) != cls._normalize_page_text(desired_text):
            page.text = desired_text
            try:
                save_page(page, "Updating ChristieBot operational status")
            except Exception as e:
                print(
                    f"[OPSTATUS] Failed to save operational status page "
                    f"{GA_config.strings['GAN operational status page']}: "
                    f"{type(e).__name__}: {e}",
                    flush=True,
                )

        return None

    @classmethod
    def clear_operational_status(cls):
        """
        Set the operational status page to the normal-state message.
        """
        return cls.write_operational_status("ChristieBot is operating normally.")

    @classmethod
    def report_operational_issue(
        cls,
        conn,
        source,
        title,
        detail,
        status_text=(
            "ChristieBot is experiencing temporary MediaWiki/API issues and may be delayed. "
            "Detailed technical information is available in the runtime logs."
        ),
    ):
        """
        Record a transient operational problem in one place.
        """
        GA_config.transient_operational_issue = True
        GAN.log(conn, source, title, detail)
        print(f"[OPSTATUS] {source} | {title} | {detail}", flush=True)
        cls.write_operational_status(status_text)
        return None

    @classmethod
    def find_enclosed_string(cls, string):
        """
        Given a string that may contain templates, return a list of top-level '{{...}}' substrings.
        This version ignores brace pairs inside HTML comments <!-- ... --> because they are not semantic.
        Assumes the caller passes text that contains a template start; works best when string starts with '{{'.
        """
        left_brace_pair_cnt = 0
        enclosed_list = []
        start_idx = None

        in_comment = False
        i = 0
        n = len(string)

        while i < n - 1:
            # Enter/exit HTML comment regions
            if not in_comment and string.startswith("<!--", i):
                in_comment = True
                i += 4
                continue

            if in_comment:
                end = string.find("-->", i)
                if end == -1:
                    # Comment runs to end of string; nothing after is semantic
                    break
                in_comment = False
                i = end + 3
                continue

            s2 = string[i:i + 2]
            if s2 == "{{":
                if left_brace_pair_cnt == 0:
                    start_idx = i
                left_brace_pair_cnt += 1
                i += 2
                continue

            if s2 == "}}":
                if left_brace_pair_cnt > 0:
                    left_brace_pair_cnt -= 1
                    if left_brace_pair_cnt == 0 and start_idx is not None:
                        enclosed_list.append(string[start_idx:i + 2])
                        start_idx = None
                i += 2
                continue

            i += 1

        return enclosed_list

    @classmethod
    def old_find_enclosed_string(cls, string): # Used to search for matching right brace pairs when getting params.
        #print("String passed to find_enclosed_string is <" + string + ">")
        left_brace_pair_cnt = 0
        enclosed_list = []
        enclosed_str_range = [0, 0]
        for i, s in enumerate(string):
            s2 = (string[i:i+2])
            if s2 == "{{":
                if left_brace_pair_cnt == 0:
                    enclosed_str_range[0] = i
                left_brace_pair_cnt += 1
            elif s2 == "}}":
                left_brace_pair_cnt -= 1
                if left_brace_pair_cnt == 0:
                    enclosed_str_range[1] = i
            if enclosed_str_range[1] > enclosed_str_range[0]:
                enclosed_list.append(string[enclosed_str_range[0]:enclosed_str_range[1]+2])
                enclosed_str_range = [0, 0]
        return enclosed_list

    @classmethod
    def mark_superseded_reviews(cls, conn):
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        cursor2 = conn.cursor(pymysql.cursors.DictCursor)
        cursor3 = conn.cursor(pymysql.cursors.DictCursor)
        sql = "select article_title, page from " + GA_config.strings['GA reviews table name'] + " where superseded_ts is null group by article_title, page having count(*) > 1"
        #print(sql)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("mark_superseded_reviews",sql,e)

        if cursor.rowcount != 0:
            # We found at least one review with a blank reviewer
            GAN.log(conn,"mark_superseded_reviews","N/A", "Found supersession candidates")
            for row in cursor.fetchall():
                GAN.log(conn,"mark_superseded_reviews","N/A", "Supersession candidates: " + str(row['article_title']) + " / " + str(row['page']))
                sql2 = "select reviewer, review_ts from " + GA_config.strings['GA reviews table name'] + " where article_title = '" + row['article_title'].replace("'","''") + "' and page = " + str(row['page']) + " order by review_ts desc"
                try:
                    cursor2.execute(sql2)
                except pymysql.Error as e:
                    GAN.notify_error("mark_superseded_reviews",sql2,e)
                if cursor2.rowcount == 0:
                    GAN.log(
                        conn,
                        "mark_superseded_reviews",
                        row['article_title'],
                        "Could not find review rows for page "
                        + str(row['page'])
                        + " while processing supersession candidates",
                    )
                else:
                    skipped_first = False
                    for row2 in cursor2.fetchall():
                        #print("Found reviewer " + row2['reviewer'] + " at time " + row2['review_ts'].strftime("%Y%m%d%H%M%S") + " for " + row['article_title'] + " / " + str(row['page']))
                        if skipped_first == False:
                            skipped_first = True
                        else:
                            # The ones after the first one are the ones that should be marked superseded.
                            sql3 = "update " + GA_config.strings['GA reviews table name'] + " set superseded_ts = '" + datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S") + "' where article_title = '"
                            sql3 += row['article_title'].replace("'","''") + "' and page = " + str(row['page']) + " and reviewer = '" + row2['reviewer'].replace("'","''") + "' and review_ts = '" + str(row2['review_ts']) + "'"
                            GAN.log(conn,"mark_superseded_reviews", row['article_title'],"marking review " + str(row['page']) + "as superseded")
                            try:
                                pass
                                cursor.execute(sql3)
                            except pymysql.Error as e:
                                conn.rollback()
                                GAN.notify_error("mark_superseded_reviews",sql3,e)
        else:
            GAN.log(conn,"mark_superseded_reviews", "N/A","nothing to mark as superseded")
        conn.commit()

    @classmethod
    def integrity_checks(cls, conn):
        cursor = conn.cursor(pymysql.cursors.DictCursor)

        # Check for a nomination record without a P/F/X to close it that does not appear in active nominations.
        sql = "select n.title, n.page from"
        sql += " (select distinct n1.title, n1.page from " + GA_config.strings['nominations table name'] + " n1"
        sql += " left join " + GA_config.strings['active nominations table name'] + " a"
        sql += "    on n1.title = a.title"
        sql += "   and n1.page = a.page"
        sql += " where a.title is null) n"
        sql += " left join (select distinct n2.title, n2.page from " + GA_config.strings['nominations table name'] + " n2 where status in ('P','F','X')) n2"
        sql += "    on n.title = n2.title"
        sql += "   and n.page = n2.page"
        sql += " where n2.title is null"
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("integrity_checks",sql,e)
        if cursor.rowcount != 0:
            # We found at least one record that has a nomination record not represented in active_nominations
            for row in cursor.fetchall():
                report_message(
                    None,
                    BotMessage(
                        kind=MessageKind.BOT_ERROR,
                        scope=MessageScope.RUN,
                        short_text=f"Found unclosed inactive nomination {row['title']}/{row['page']}",
                        source="GAN.integrity_checks",
                    ),
                )

        # Check for more than one active nomination record for any article.
        sql = "select title from " + GA_config.strings['active nominations table name'] + " group by title having count(*) > 1"
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("integrity_checks",sql,e)
        if cursor.rowcount != 0:
            # We found at least one article that has multiple active nomination records
            for row in cursor.fetchall():
                report_message(
                    None,
                    BotMessage(
                        kind=MessageKind.BOT_ERROR,
                        scope=MessageScope.RUN,
                        short_text=f"Found multiple active nominations for {row['title']}",
                        source="GAN.integrity_checks",
                    ),
                )

        # Check for any reviewers with a blank reviewer name in nominations table
        sql = "select title, page from " + GA_config.strings['nominations table name'] + " where reviewer = '' and status in ('H','2','R','P','F');"
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("integrity_checks",sql,e)
        if cursor.rowcount != 0:
            # We found at least one review with a blank reviewer
            for row in cursor.fetchall():
                report_message(
                    None,
                    BotMessage(
                        kind=MessageKind.BOT_ERROR,
                        scope=MessageScope.RUN,
                        short_text=(
                            f"Found blank reviewer in {GA_config.strings['nominations table name']} "
                            f"for {row['title']} / {row['page']}"
                        ),
                        source="GAN.integrity_checks",
                    ),
                )
        
        # Check for any reviewers with a blank reviewer name in GA_reviews table
        sql = "select article_title, page from " + GA_config.strings['GA reviews table name'] + " where reviewer = '';"
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("integrity_checks",sql,e)
        if cursor.rowcount != 0:
            # We found at least one review with a blank reviewer
            for row in cursor.fetchall():
                report_message(
                    None,
                    BotMessage(
                        kind=MessageKind.BOT_ERROR,
                        scope=MessageScope.RUN,
                        short_text=(
                            f"Found blank reviewer in {GA_config.strings['GA reviews table name']} "
                            f"for {row['article_title']} / {row['page']}"
                        ),
                        source="GAN.integrity_checks",
                    ),
                )
        
        # Check for duplicate GA_review records -- same reviewer recorded more than once for a given review
        sql = "select article_title, page, reviewer from " + GA_config.strings['GA reviews table name'] + " group by article_title, page, reviewer having count(*) > 1"
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("integrity_checks",sql,e)
        if cursor.rowcount != 0:
            # We found at least one article that has a duplicate reviewer
            for row in cursor.fetchall():
                report_message(
                    None,
                    BotMessage(
                        kind=MessageKind.BOT_ERROR,
                        scope=MessageScope.RUN,
                        short_text=f"Found duplicate reviewer for {row['article_title']} / {row['page']}",
                        source="GAN.integrity_checks",
                    ),
                )

        return None

class Name_changes:

    @classmethod
    def get_name_changes(cls, conn): # Build a dictionary from the name_changes table
        name_changes = {}
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        sql = "select n.old_name, n.new_name from " + GA_config.strings['name changes table name'] + " n "
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("initialize name changes dictionary",sql,e)
        for row in cursor.fetchall():
            name_changes[row['old_name']] = row['new_name']
        return name_changes

class GAN_history:

    @classmethod
    def analyse_a_page(cls, conn, site, GA_page_title):
        review_page = pywikibot.Page(site, GA_page_title)
        if not review_page.exists():
            print("Review page " + GA_page_title + " no longer exists")
            pass
        elif review_page.title()[-1:] not in ['1','2','3','4','5','6','7','8','9','0']:
            GAN.log(conn,"analyse_a_page",review_page.title(),"Not a GA subpage")
        else:
            review_page_num = int(review_page.title()[-1:])
            try:
                review_page_text = review_page.get()
                # Here we know it's not a redirect page because the get didn't raise an error
                reviewer = review_page.oldest_revision['user']
                review_ts = review_page.oldest_revision['timestamp']
                article_title = review_page.title()[5:-4]
                #GAN.log(conn,"analyse_a_page",article_title, "reviewer is " + reviewer + "; review was started " + str(review_ts))
                if GAN_history.is_already_inserted(conn, site, reviewer, article_title, review_page_num, review_ts):
                    GAN.log(conn,"analyse_a_page",review_page.title(),"Skipping review for page " + str(review_page_num) + " -- already inserted")
                else:
                    GAN_history.insert_historical_GA_review(conn, site, reviewer, article_title, review_page_num, review_ts)
            except pywikibot.exceptions.IsRedirectPageError as e:
                review_page_redir_target = review_page.getRedirectTarget()
                if review_page_redir_target.exists():
                    reviewer = review_page_redir_target.oldest_revision['user']
                    review_ts = review_page_redir_target.oldest_revision['timestamp']
                    article_title = review_page_redir_target.title()[5:-4]
                    #GAN.log(conn,"analyse_a_page",review_page.title(), "Reviewer is " + reviewer + "; review was started " + str(review_ts))
                    if GAN_history.is_already_inserted(conn, site, reviewer, article_title, review_page_num, review_ts):
                        GAN.log(conn,"analyse_a_page",review_page.title(),"Skipping review for page " + str(review_page_num) + " -- already inserted")
                    else:
                        GAN_history.insert_historical_GA_review(conn, site, reviewer, article_title, review_page_num, review_ts)
                else:
                    GAN.log(conn,"analyse_a_page",review_page.title(), "Redirect target page " + review_page_redir_target.title() + " does not exist")

    @classmethod
    def is_already_inserted(cls, conn, site, reviewer, article_title, page_num, review_ts):
        sql = "select * from " + GA_config.strings['historical GA reviews table name'] + " where reviewer = '" + reviewer.replace("'","''") + "' and article_title = '" + article_title.replace("'","''") + "' and page = " + str(page_num) + " and review_ts = '" + review_ts.strftime("%Y-%m-%d %H:%M:%S") + "'"
        #GAN.log(conn,"is_already_inserted",article_title, "sql is " + sql)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("is_already_inserted",sql,e)
            return(True)
        if cursor.rowcount != 0:
            return(True)
        else:
            return(False)

    @classmethod
    def insert_historical_GA_review(cls, conn, site, reviewer, article_title, page_num, review_ts):
        GAN.log(conn,"scan_for_new_pages", article_title,"inserting into historical reviews table")
        sql = "insert into " + GA_config.strings['historical GA reviews table name'] + " (reviewer, article_title, page, review_ts) values ('" + reviewer.replace("'","''") + "','" + article_title.replace("'","''") + "'," + str(page_num) + ",'" + str(review_ts) + "')"
        #GAN.log(conn,"insert_historical_GA_review",article_title, "sql is " + sql)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("insert_historical_GA_review",sql,e)
            conn.rollback()
        conn.commit()
        return(None)

    @classmethod
    def record_historical_reviewer_run(cls, conn, reviewer, method):
        GAN.log(conn,"scan_for_new_pages", article_title,"inserting into historical reviewer runs table")
        sql = "insert into " + GA_config.strings['historical reviewer_runs table name'] + " (reviewer, method, run_ts) values ('" + reviewer.replace("'","''") + "','" + method.replace("'","''") + "','" + str(datetime.datetime.utcnow()) + "')"
        #GAN.log(conn,"record_historical_reviewer_run","N/A", "sql is " + sql)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("record_historical_reviewer_run",sql,e)
            conn.rollback()
        conn.commit()
        return(None)

    @classmethod
    def run_exists(cls, conn, reviewer, method):
        sql = "select * from " + GA_config.strings['historical reviewer_runs table name'] + " where reviewer = '" + reviewer.replace("'","''") + "' and method = '" + method.replace("'","''") + "'"
        GAN.log(conn,"run_exists","N/A", "sql is " + sql)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        try:
            cursor.execute(sql)
        except pymysql.Error as e:
            GAN.notify_error("run_exists",sql,e)
            return(True)
        if cursor.rowcount != 0:
            return(True)
        else:
            return(False)