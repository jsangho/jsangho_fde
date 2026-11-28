# 오류 분석: dev_v3

- 유형 혼동(경계 같고 유형 다름): 88건
- 놓침 FN: 74건, 잘못 낸 FP: 101건
- 경계가 어긋난 개체: 63건

## 유형 혼동 (정답 → 예측)
### ('person-other', 'person-politician') (4건)
- `Mary Coughlan` — In September 2008 , the then-Minister for Enterprise , Trade and Employment Mary Coughlan announced that the Comptroller and Auditor General would undertake an 
- `Surgaci` — The following year , he married his younger sister to Surgaci to formalise the alliance .
- `Hayri Kozakçıoğlu` — According to a news published in September 1993 by the Turkish media , Hayri Kozakçıoğlu was accused of having peculated by transferring 2 billion Turkish Lira 
### ('person-politician', 'person-other') (4건)
- `Crimthann` — The woman accepts , though she has fallen in love with Crimthann and would prefer to marry him .
- `Karin` — Karin became respected and liked in Finland ; during the great peasant rebellion Cudgel War in 1596–97 , the rebels refrained from plundering her estate .
- `Limbaugh` — Limbaugh has argued the `` party-of-no '' conservative course for the Republicans vigorously , notably since six weeks after Obama 's inauguration , and has bee
### ('person-politician', 'person-soldier') (4건)
- `McNamara` — McNamara , Houston and Binskin are former Australian Defence Force chiefs ; as of July 2018 , General Angus Campbell is the current chief of the Australian Defe
- `Angus Campbell` — McNamara , Houston and Binskin are former Australian Defence Force chiefs ; as of July 2018 , General Angus Campbell is the current chief of the Australian Defe
- `Houston` — McNamara , Houston and Binskin are former Australian Defence Force chiefs ; as of July 2018 , General Angus Campbell is the current chief of the Australian Defe
### ('organization-other', 'organization-government/governmentagency') (4건)
- `British Army` — The 34th Regiment of Foot was an infantry regiment of the British Army , raised in 1702 .
- `34th Regiment of Foot` — The 34th Regiment of Foot was an infantry regiment of the British Army , raised in 1702 .
- `National Air and Space Intelligence Center` — On 7 May 2010 the DoD and the Air Force decided to assign the 178th a new mission as a ground control station for the General Atomics MQ-1 Predator and an exten
### ('organization-sportsteam', 'location-GPE') (3건)
- `Kidsgrove` — Kidsgrove finished in 15th place in 2015–16 .
- `Thailand` — She was a part of Indian Team in the 2011 BWF Double Star Sudirman Cup mixed team who managed to reach the quarterfinals of this elite mixed team event for the 
- `India` — She was a part of Indian Team in the 2011 BWF Double Star Sudirman Cup mixed team who managed to reach the quarterfinals of this elite mixed team event for the 
### ('product-car', 'person-other') (3건)
- `Wagoner` — Wagoner , Mulally and Nardelli each drove separately to Washington for a December 2 Congressional hearing in hybrid electric vehicles after the above-noted crit
- `Mulally` — Wagoner , Mulally and Nardelli each drove separately to Washington for a December 2 Congressional hearing in hybrid electric vehicles after the above-noted crit
- `Nardelli` — Wagoner , Mulally and Nardelli each drove separately to Washington for a December 2 Congressional hearing in hybrid electric vehicles after the above-noted crit
### ('location-other', 'location-GPE') (3건)
- `Chinatown` — Uncle 7 's elaborate Chinatown funeral becomes the scene for a complex shootout between the various parties .
- `Lamattak` — Mohammad Hashem was born in 1928 in the village of Lamattak , Kunar , Afghanistan to the Mir Zaman Khan , who fought in the Third Anglo-Afghan War and was a gen
- `Swindon` — 3717 `` City of Truro '' , returned to STEAM – Museum of the Great Western Railway ( located at the site of the old railway works in Swindon ) , and both were p
### ('person-other', 'person-soldier') (3건)
- `Millican` — The following year , LTJG Millican reported for duty aboard the USS R-4 ( SS-81 ) .
- `Mohammad Hashem` — Mohammad Hashem was born in 1928 in the village of Lamattak , Kunar , Afghanistan to the Mir Zaman Khan , who fought in the Third Anglo-Afghan War and was a gen
- `Marshall` — Less well known , but perhaps more significant , was Marshall 's effort to assemble German officers after the war to write histories and analyses of battles in 
### ('organization-government/governmentagency', 'location-GPE') (3건)
- `USSR` — After that , during 1956 , various teams of Syrians went to Eastern Bloc countries Czechoslovakia , Poland and USSR - for arms , artillery , Mig-17 training cou
- `Zanzibar` — The union of Tanganyika and Zanzibar and the Zanzibar revolution are subjects Mwakikagile has also addressed in detail in two of his other books : `` Why Tangan
- `Tanganyika` — The union of Tanganyika and Zanzibar and the Zanzibar revolution are subjects Mwakikagile has also addressed in detail in two of his other books : `` Why Tangan
### ('building-other', 'organization-religion') (2건)
- `St. Peter Cathedral Vicariate` — The St. Peter Cathedral Vicariate consists of Marquette County , Michigan , and includes the St. Peter Cathedral in Marquette and St. John the Evangelist Church
- `Klosterneuburg Monastery` — Nussdorf was officially mentioned for the first time in a deed from the Klosterneuburg Monastery from 1114 as Nuzdorf .
### ('person-director', 'person-scholar') (2건)
- `Jonathan Bate` — Other garden plays have included The Tempest on the lake , directed by Nevill Coghill in 1949 , and Twelfth Night in the Provost 's garden , directed by Provost
- `Bernhard Grzimek` — Bernhard Grzimek was director of the zoo after World War II from 1945 until 1974 .
### ('person-other', 'organization-company') (2건)
- `Envi Adventures` — The Troutdale Airport serves as a base for scenic aerial tours of the Columbia River Gorge provided by Envi Adventures .
- `Naughty Dog` — Naughty Dog missed the original release date , delaying the game for further polishing .
### ('person-other', 'person-scholar') (2건)
- `Ramanuja` — During the 11th century AD Ramanuja , a founder of Sri Vaishnava traditions of Vaisnavism had established the Pancharatra system of Vaisnavism for his followers
- `Jonathan Edwards` — Jonathan Edwards and Vice-President Aaron Burr .
### ('location-island', 'location-GPE') (2건)
- `Iceland` — This type of eruption occurs most often at hotspot volcanoes such as Kīlauea on Hawaii 's big island and in Iceland , though it can occur near subduction zones 
- `Solomon Islands` — Ughele is an Oceanic language spoken by about 1200 people on Rendova Island , located in the Western Province of the Solomon Islands .
### ('person-other', 'person-athlete') (2건)
- `Dynamite Jack Evans` — In June 1977 , Sharpe returned to the WWWF where he formed a tag team with Dynamite Jack Evans ( who was working in the WWWF in preliminary and mid card matches
- `Sharpe` — In June 1977 , Sharpe returned to the WWWF where he formed a tag team with Dynamite Jack Evans ( who was working in the WWWF in preliminary and mid card matches
### ('organization-company', 'organization-sportsleague') (2건)
- `WWWF` — In June 1977 , Sharpe returned to the WWWF where he formed a tag team with Dynamite Jack Evans ( who was working in the WWWF in preliminary and mid card matches
- `WWWF` — In June 1977 , Sharpe returned to the WWWF where he formed a tag team with Dynamite Jack Evans ( who was working in the WWWF in preliminary and mid card matches
### ('building-other', 'product-other') (2건)
- `Voodoo` — The ride was renamed Possessed after the 2008 season to resolve a conflict with Six Flags , which held the rights to the name Voodoo .
- `Possessed` — The ride was renamed Possessed after the 2008 season to resolve a conflict with Six Flags , which held the rights to the name Voodoo .
### ('person-director', 'person-artist/author') (2건)
- `Robert C. Cooper` — Played by former `` Farscape `` actress Claudia Black , Vala was created by Damian Kindler and Robert C. Cooper as a guest character for the season 8 episode ``
- `Damian Kindler` — Played by former `` Farscape `` actress Claudia Black , Vala was created by Damian Kindler and Robert C. Cooper as a guest character for the season 8 episode ``
### ('art-film', 'person-artist/author') (2건)
- `A-Trak` — In October they played on the same bill as Empire of the Sun , A-Trak and Mord Fustang at Spookfest .
- `Mord Fustang` — In October they played on the same bill as Empire of the Sun , A-Trak and Mord Fustang at Spookfest .
### ('person-other', 'person-artist/author') (2건)
- `Wang Shu` — In an interview with the `` Los Angeles Times `` , Wang Shu expressed his sentiment that Lu Wenyu deserved to share the Pritzker Prize with him .
- `Lu Wenyu` — In an interview with the `` Los Angeles Times `` , Wang Shu expressed his sentiment that Lu Wenyu deserved to share the Pritzker Prize with him .
### ('person-other', 'location-GPE') (2건)
- `Nussdorf` — Nussdorf was officially mentioned for the first time in a deed from the Klosterneuburg Monastery from 1114 as Nuzdorf .
- `Nuzdorf` — Nussdorf was officially mentioned for the first time in a deed from the Klosterneuburg Monastery from 1114 as Nuzdorf .
### ('building-other', 'location-road/railway/highway/transit') (1건)
- `Raftsund Bridge` — The Raftsund Bridge ( ) is a two-lane cantilever road bridge in Hadsel Municipality in Nordland county , Norway .
### ('organization-education', 'building-sportsfacility') (1건)
- `Tenerife Top Training Center` — During the summer he teaches courses in Europe and has trained at the Tenerife Top Training Center .
### ('other-biologything', 'other-livingthing') (1건)
- `lactobacillus` — The fermentation of the lactobacillus produces a cloudy appearance , stronger-tasting and spicier flavour compared to ginger ale .
### ('product-car', 'organization-government/governmentagency') (1건)
- `FÁS` — In September 2008 , the then-Minister for Enterprise , Trade and Employment Mary Coughlan announced that the Comptroller and Auditor General would undertake an 
### ('building-other', 'art-writtenart') (1건)
- `Kaogongji` — Guidelines put into written form in the Kaogongji during the Spring and Autumn period ( 770-476 BC ) stated : `` a capital city should be square on plan .
### ('organization-sportsteam', 'organization-sportsleague') (1건)
- `QMJHL` — Further west is the Robert Guertin Arena ( Carillon Street ) which is home to the QMJHL team , the Gatineau Olympiques .
### ('event-sportsevent', 'organization-sportsleague') (1건)
- `Repco Supercars Championship` — The team competes in the Repco Supercars Championship with two Holden ZB Commodores .
### ('location-bodiesofwater', 'location-GPE') (1건)
- `Yukon` — In 1885 , Lt. Henry T. Allen and four others left the Gulf of Alaska , followed the Copper River , crossed a mountain range , and traveled down the Tanana River
### ('person-artist/author', 'person-other') (1건)
- `Nanette Licari` — Original member Nanette Licari was brought back .
### ('organization-politicalparty', 'location-GPE') (1건)
- `Soviet` — Because of the economic recovery and the end of the occupation in 1955 , the protective power of the Soviet occupiers was lost to the KPÖ .
### ('location-GPE', 'location-island') (1건)
- `Zanzibar Archipelago` — Pemba Airport is an airport in the Zanzibar Archipelago located on Pemba Island .
### ('location-other', 'organization-government/governmentagency') (1건)
- `Port of San Francisco` — Ridley was an English sailor who was captain of the Port of San Francisco , and had married Presentación Briones .
### ('art-other', 'art-broadcastprogram') (1건)
- `The Bonnie Hunt Show` — On September 17 , 2009 , Williams was a guest on The Bonnie Hunt Show .
### ('location-road/railway/highway/transit', 'location-other') (1건)
- `Long Path` — It is tall and is accessible via a trail , part of the Long Path , which branches off from the main trail in Sam 's Point Preserve .
### ('location-other', 'location-park') (1건)
- `Sam 's Point Preserve` — It is tall and is accessible via a trail , part of the Long Path , which branches off from the main trail in Sam 's Point Preserve .
### ('location-other', 'building-other') (1건)
- `Rollins Dam` — In the inspection reports from the past five years , Rollins Dam had a not fully operational valve in 2014 .
### ('event-other', 'event-attack/battle/war/militaryconflict') (1건)
- `Polish January Uprising` — In 1863 he was imprisoned for his support of the Polish January Uprising in the Russian partition and spent his jail time in Olsztyn ( Allenstein ) , Berlin , a
### ('product-car', 'product-other') (1건)
- `Graham-Bradley` — ( The lack of a trade-in program proved to be a serious impediment to the sale of Graham-Bradley tractors from Graham-Paige Motors Corp. by Sears in the late 19
### ('person-soldier', 'person-politician') (1건)
- `Jean Séguier` — His grandfather , Pierre Séguier ( 1504–1580 ) , was `` président à mortier '' in the parliament of Paris from 1554 to 1576 , and the chancellor 's father , Jea
### ('other-medical', 'other-chemicalthing') (1건)
- `gossypol` — However , gossypol also had serious flaws .
### ('person-other', 'location-park') (1건)
- `Kennywood` — When Kennywood expanded its fairgrounds in 1995 , its new Lost Kennywood section was patterned after its former competitor , centered on a shoot-the-chutes ride
### ('organization-other', 'organization-education') (1건)
- `BSIA` — The BSIA , with its degree-granting partners Wilfrid Laurier University and University of Waterloo , offers four degrees programs :
### ('organization-company', 'organization-showorganization') (1건)
- `Flambeaux Fire` — Altair appeared in a Flambeaux Fire production of `` The Calling `` between 2010 and 2013 ; the show was a fire musical set in Brooklyn , starring Altair as a y
### ('location-GPE', 'location-bodiesofwater') (1건)
- `Hillsborough` — The brook descends rapidly northeast to the village of East Washington , then turns south and enters Hillsborough .
### ('art-film', 'art-broadcastprogram') (1건)
- `Farscape` — Played by former `` Farscape `` actress Claudia Black , Vala was created by Damian Kindler and Robert C. Cooper as a guest character for the season 8 episode ``
### ('location-GPE', 'person-other') (1건)
- `Mutahar` — With the transfer of the capital to Jakarta , Mutahar did not see any flag raising ceremonies until 1966 at the Merdeka Palace but the flag raising method still
### ('art-film', 'organization-showorganization') (1건)
- `Empire of the Sun` — In October they played on the same bill as Empire of the Sun , A-Trak and Mord Fustang at Spookfest .
### ('organization-education', 'organization-other') (1건)
- `American Film Institute` — He has won multiple Producers ’ Guild and Writers ’ Guild Awards as well as recognition from the American Film Institute .
### ('other-award', 'event-sportsevent') (1건)
- `No Bull 5` — Each driver who finished in the top 5 in the previous No Bull 5 race was eligible to win in the next race selected , along with a fan .
### ('art-writtenart', 'organization-media/newspaper') (1건)
- `Los Angeles Times` — In an interview with the `` Los Angeles Times `` , Wang Shu expressed his sentiment that Lu Wenyu deserved to share the Pritzker Prize with him .
### ('location-bodiesofwater', 'location-other') (1건)
- `Juneau Icefield` — Some of the highest mountains in the B oundary Ranges are : Mount Ratz , ; Chutine Peak , ; and Devils Thumb , , all in the Stikine Icecap region ; and Devils P
### ('organization-other', 'building-other') (1건)
- `Plato 's Retreat` — From 1977 until 1980 , The Ansonia Hotel 's basement was home to Plato 's Retreat , an open door swinger sex club .
### ('location-GPE', 'person-artist/author') (1건)
- `Mwakikagile` — The union of Tanganyika and Zanzibar and the Zanzibar revolution are subjects Mwakikagile has also addressed in detail in two of his other books : `` Why Tangan

## 경계 어긋남 (정답 유형 → 예측 유형)
### ('product-ship', 'product-ship') (5건)
- `정답 'RMS `` Baltic ''' / 예측 'RMS `` Baltic'` — It was also the home port of many great ships , including RMS `` Baltic '' and the ill-starred `` Tayleur `` , MV `` Derbyshire '' , HMHS `` Britannic '' , RMS 
- `정답 'MV `` Derbyshire ''' / 예측 'MV `` Derbyshire'` — It was also the home port of many great ships , including RMS `` Baltic '' and the ill-starred `` Tayleur `` , MV `` Derbyshire '' , HMHS `` Britannic '' , RMS 
- `정답 'HMHS `` Britannic ''' / 예측 'HMHS `` Britannic'` — It was also the home port of many great ships , including RMS `` Baltic '' and the ill-starred `` Tayleur `` , MV `` Derbyshire '' , HMHS `` Britannic '' , RMS 
### ('location-GPE', 'location-GPE') (4건)
- `정답 'Africa' / 예측 'East Africa'` — Charcoal is the standard cooking fuel in East Africa .
- `정답 'Nordland' / 예측 'Nordland county'` — The Raftsund Bridge ( ) is a two-lane cantilever road bridge in Hadsel Municipality in Nordland county , Norway .
- `정답 'Marquette County' / 예측 'Marquette County ,'` — The St. Peter Cathedral Vicariate consists of Marquette County , Michigan , and includes the St. Peter Cathedral in Marquette and St. John the Evangelist Church
### ('product-car', 'product-car') (3건)
- `정답 ''61–'69 Lincoln Continental' / 예측 'Lincoln Continental'` — Some cars , mostly from the 1960s and 1970s , had variable-speed , hydraulically-driven wipers , most notably the '61–'69 Lincoln Continental , ' 69–'71 Lincoln
- `정답 '69–'71 Lincoln Continental Mark III' / 예측 'Lincoln Continental Mark III'` — Some cars , mostly from the 1960s and 1970s , had variable-speed , hydraulically-driven wipers , most notably the '61–'69 Lincoln Continental , ' 69–'71 Lincoln
- `정답 ''63–'71 Ford Thunderbird' / 예측 'Ford Thunderbird'` — Some cars , mostly from the 1960s and 1970s , had variable-speed , hydraulically-driven wipers , most notably the '61–'69 Lincoln Continental , ' 69–'71 Lincoln
### ('person-politician', 'person-politician') (3건)
- `정답 'Amanullah Khan' / 예측 'King Amanullah Khan'` — Mohammad Hashem was born in 1928 in the village of Lamattak , Kunar , Afghanistan to the Mir Zaman Khan , who fought in the Third Anglo-Afghan War and was a gen
- `정답 'Obama' / 예측 'President Obama'` — De Posada has stated that he believes race relations between Latinos and African Americans have been strained in a `` traditional '' manner with President Obama
- `정답 'Fianna Fáil candidate John Ormonde' / 예측 'John Ormonde'` — The seat was won by the Fianna Fáil candidate John Ormonde .
### ('person-other', 'person-other') (2건)
- `정답 'Praxedes' / 예측 'Saints Praxedes and Pudentiana'` — The bones of Saints Praxedes and Pudentiana were contained in the catacomb until they were moved in the 9th century by Pope Paschal I to be housed in the rebuil
- `정답 'Paschal I' / 예측 'Pope Paschal I'` — The bones of Saints Praxedes and Pudentiana were contained in the catacomb until they were moved in the 9th century by Pope Paschal I to be housed in the rebuil
### ('organization-sportsteam', 'organization-sportsteam') (2건)
- `정답 'Columbia game' / 예측 'Columbia'` — The Columbia game was part of a nine-game eastern trip .
- `정답 'the Gatineau Olympiques' / 예측 'Gatineau Olympiques'` — Further west is the Robert Guertin Arena ( Carillon Street ) which is home to the QMJHL team , the Gatineau Olympiques .
### ('product-other', 'product-other') (2건)
- `정답 'the Dingo Mini Digger' / 예측 'Dingo Mini Digger'` — They are the manufacturers of the Dingo Mini Digger which was previously known as the Dingo Mini Loader .
- `정답 'the Dingo Mini Loader' / 예측 'Dingo Mini Loader'` — They are the manufacturers of the Dingo Mini Digger which was previously known as the Dingo Mini Loader .
### ('art-broadcastprogram', 'art-writtenart') (2건)
- `정답 'The Tempest on the lake' / 예측 'The Tempest'` — Other garden plays have included The Tempest on the lake , directed by Nevill Coghill in 1949 , and Twelfth Night in the Provost 's garden , directed by Provost
- `정답 'Twelfth Night in the Provost 's garden' / 예측 'Twelfth Night'` — Other garden plays have included The Tempest on the lake , directed by Nevill Coghill in 1949 , and Twelfth Night in the Provost 's garden , directed by Provost
### ('location-bodiesofwater', 'location-bodiesofwater') (2건)
- `정답 'Kanuti and Koyukuk rivers' / 예측 'Kanuti'` — In 1885 , Lt. Henry T. Allen and four others left the Gulf of Alaska , followed the Copper River , crossed a mountain range , and traveled down the Tanana River
- `정답 'Kanuti and Koyukuk rivers' / 예측 'Koyukuk'` — In 1885 , Lt. Henry T. Allen and four others left the Gulf of Alaska , followed the Copper River , crossed a mountain range , and traveled down the Tanana River
### ('location-GPE', 'organization-sportsteam') (2건)
- `정답 'Philadelphia' / 예측 'Philadelphia Flyers'` — The Sabres that year made it all the way to the Stanley Cup Finals before being defeated by the Philadelphia Flyers .
- `정답 'Indian' / 예측 'Indian Team'` — She was a part of Indian Team in the 2011 BWF Double Star Sudirman Cup mixed team who managed to reach the quarterfinals of this elite mixed team event for the 
### ('art-music', 'art-music') (2건)
- `정답 'Do n't Walk Away , Susanne' / 예측 'Do n't Walk Away'` — The record includes three singles : `` A World Without You ( Michelle ) `` , `` Do n't Walk Away , Susanne `` , and `` Lovers in the Sand `` .
- `정답 'Do n't Walk Away , Susanne' / 예측 'Susanne'` — The record includes three singles : `` A World Without You ( Michelle ) `` , `` Do n't Walk Away , Susanne `` , and `` Lovers in the Sand `` .
### ('product-airplane', 'product-airplane') (2건)
- `정답 'General Atomics MQ-1 Predator' / 예측 'MQ-1 Predator'` — On 7 May 2010 the DoD and the Air Force decided to assign the 178th a new mission as a ground control station for the General Atomics MQ-1 Predator and an exten
- `정답 'Focke Achgelis Fa 223 `` Drache ''' / 예측 'Focke Achgelis Fa 223'` — The Fafnir powered a number of German prewar designs , including the Focke-Wulf Fw 200 , Henschel Hs 126 , Dornier Do 24 and Dornier Do 17 , as well as the Fock
### ('other-law', 'other-law') (1건)
- `정답 'Article 155 of the Spanish Constitution' / 예측 'Spanish Constitution'` — On Friday , October 27 , 2017 , the Senate of Spain ( Senado ) voted 214 to 47 to invoke Article 155 of the Spanish Constitution over Catalonia after the Catala
### ('organization-other', 'building-hospital') (1건)
- `정답 'Basic Sciences at Norris Cotton Cancer Center' / 예측 'Norris Cotton Cancer Center'` — Brenner conducted post-doctoral research at Brandeis University with Gregory Petsko and then took his first academic position at Thomas Jefferson University in 
### ('location-GPE', 'organization-government/governmentagency') (1건)
- `정답 'U.S .' / 예측 'U.S . Government'` — In 1967 , the U.S . Government licensed the camp to the Puerto Rico National Guard .
### ('location-GPE', 'other-language') (1건)
- `정답 'Greek' / 예측 'Ancient Greek'` — In Greek mythology , Autolaus ( Ancient Greek : Αὐτόλαος ) was a son of Arcas .
### ('event-protest', 'event-attack/battle/war/militaryconflict') (1건)
- `정답 'Hungarian uprising' / 예측 '1956 Hungarian uprising'` — The WPC led the international peace movement in the decade after the Second World War , but its failure to speak out against the Soviet suppression of the 1956 
### ('person-soldier', 'person-soldier') (1건)
- `정답 'Lt. Henry T. Allen' / 예측 'Henry T. Allen'` — In 1885 , Lt. Henry T. Allen and four others left the Gulf of Alaska , followed the Copper River , crossed a mountain range , and traveled down the Tanana River
### ('organization-other', 'organization-education') (1건)
- `정답 'Institute for Theoretical Physics in Copenhagen' / 예측 'Institute for Theoretical Physics'` — In his 1931 monograph on the `` Constitution of Atomic Nuclei and Radioactivity '' , George Gamow , then at the Institute for Theoretical Physics in Copenhagen 
### ('organization-other', 'location-GPE') (1건)
- `정답 'Institute for Theoretical Physics in Copenhagen' / 예측 'Copenhagen'` — In his 1931 monograph on the `` Constitution of Atomic Nuclei and Radioactivity '' , George Gamow , then at the Institute for Theoretical Physics in Copenhagen 
### ('other-educationaldegree', 'other-educationaldegree') (1건)
- `정답 'Honorary Doctorate in Science' / 예측 'Honorary Doctorate'` — In 2003 he was awarded an Honorary Doctorate in Science from Murdoch University .
### ('event-other', 'organization-politicalparty') (1건)
- `정답 'Tea Party' / 예측 'Tea Party movement'` — Limbaugh has argued the `` party-of-no '' conservative course for the Republicans vigorously , notably since six weeks after Obama 's inauguration , and has bee
### ('art-film', 'art-film') (1건)
- `정답 'Saga of the Viking Women and Their Voyage to the Waters of the Great Sea Serpent' / 예측 'The Saga of the Viking Women and Their Voyage to the Waters of the Great Sea Serpent'` — The Saga of the Viking Women and Their Voyage to the Waters of the Great Sea Serpent ( also known as The Viking Women and the Sea Serpent ) is a 1958 film direc
### ('event-sportsevent', 'event-sportsevent') (1건)
- `정답 'Summer Olympics' / 예측 '1976 Summer Olympics'` — At the 1976 Summer Olympics in Montreal , he again crewed the eight which this time won the Bronze medal .
### ('product-software', 'product-other') (1건)
- `정답 'iTunes' / 예측 'iTunes LPs'` — `` The Resistance `` was released on iTunes as one of the first iTunes LPs .
### ('organization-education', 'location-GPE') (1건)
- `정답 'Melbourne universities' / 예측 'Melbourne'` — Melbourne universities have campuses all over Australia and some internationally .
### ('organization-company', 'organization-company') (1건)
- `정답 'Graham-Paige' / 예측 'Graham-Paige Motors Corp.'` — ( The lack of a trade-in program proved to be a serious impediment to the sale of Graham-Bradley tractors from Graham-Paige Motors Corp. by Sears in the late 19
### ('organization-government/governmentagency', 'organization-government/governmentagency') (1건)
- `정답 'Australian Defence Force' / 예측 'Australian Defence Force .'` — McNamara , Houston and Binskin are former Australian Defence Force chiefs ; as of July 2018 , General Angus Campbell is the current chief of the Australian Defe
### ('organization-other', 'organization-other') (1건)
- `정답 'III Corps divisions' / 예측 'III Corps'` — The III Corps divisions had lost more than and had failed to capture La Boisselle or Ovillers ; only small footholds had been gained on the XV Corps boundary an
### ('organization-media/newspaper', 'organization-media/newspaper') (1건)
- `정답 'Latvijas Televīzija' / 예측 'Latvijas Televīzija ('` — The Latvian broadcaster Latvijas Televīzija ( LTV ) organized the national final `` Supernova 2020 `` in order to select the Latvian entry for the 2020 contest 
### ('event-other', 'event-other') (1건)
- `정답 'Supernova 2020' / 예측 'Supernova 2020 ``'` — The Latvian broadcaster Latvijas Televīzija ( LTV ) organized the national final `` Supernova 2020 `` in order to select the Latvian entry for the 2020 contest 
### ('organization-other', 'other-award') (1건)
- `정답 'Producers ’ Guild' / 예측 'Producers ’ Guild and Writers ’ Guild Awards'` — He has won multiple Producers ’ Guild and Writers ’ Guild Awards as well as recognition from the American Film Institute .
### ('building-restaurant', 'location-GPE') (1건)
- `정답 'Canada 's Harvey 's burger chain' / 예측 'Canada'` — Due to a trademark dispute with Canada 's Harvey 's burger chain , the Hardee 's brand name can not be used in the country .
### ('building-restaurant', 'organization-company') (1건)
- `정답 'Canada 's Harvey 's burger chain' / 예측 'Harvey 's'` — Due to a trademark dispute with Canada 's Harvey 's burger chain , the Hardee 's brand name can not be used in the country .
### ('person-other', 'organization-company') (1건)
- `정답 'Hardee' / 예측 'Hardee 's'` — Due to a trademark dispute with Canada 's Harvey 's burger chain , the Hardee 's brand name can not be used in the country .
### ('person-athlete', 'person-athlete') (1건)
- `정답 'Chris Chandle' / 예측 'Chris Chandle r'` — In 1996 , McNair remained a backup to Chris Chandle r until starting a game on December 8 in Week 15 against the Jacksonville Jaguars .
### ('location-GPE', 'event-other') (1건)
- `정답 'Swindon' / 예측 'Swindon 175'` — 3717 `` City of Truro '' , returned to STEAM – Museum of the Great Western Railway ( located at the site of the old railway works in Swindon ) , and both were p
### ('person-politician', 'organization-politicalparty') (1건)
- `정답 'Fianna Fáil candidate John Ormonde' / 예측 'Fianna Fáil'` — The seat was won by the Fianna Fáil candidate John Ormonde .
### ('location-mountain', 'location-mountain') (1건)
- `정답 'oundary Ranges' / 예측 'B oundary Ranges'` — Some of the highest mountains in the B oundary Ranges are : Mount Ratz , ; Chutine Peak , ; and Devils Thumb , , all in the Stikine Icecap region ; and Devils P
### ('product-airplane', 'organization-company') (1건)
- `정답 'General Atomics MQ-1 Predator' / 예측 'General Atomics'` — On 7 May 2010 the DoD and the Air Force decided to assign the 178th a new mission as a ground control station for the General Atomics MQ-1 Predator and an exten
### ('location-other', 'location-other') (1건)
- `정답 'Jiu Valley community' / 예측 'Jiu Valley'` — Each mine closure is widely felt in the Jiu Valley community .
### ('organization-government/governmentagency', 'event-other') (1건)
- `정답 'Zanzibar' / 예측 'Zanzibar revolution'` — The union of Tanganyika and Zanzibar and the Zanzibar revolution are subjects Mwakikagile has also addressed in detail in two of his other books : `` Why Tangan
### ('organization-government/governmentagency', 'art-writtenart') (1건)
- `정답 'Tanganyika' / 예측 'Why Tanganyika united with Zanzibar to form Tanzania'` — The union of Tanganyika and Zanzibar and the Zanzibar revolution are subjects Mwakikagile has also addressed in detail in two of his other books : `` Why Tangan
### ('location-GPE', 'art-writtenart') (1건)
- `정답 'Africa' / 예측 'Africa in The Sixties'` — The union of Tanganyika and Zanzibar and the Zanzibar revolution are subjects Mwakikagile has also addressed in detail in two of his other books : `` Why Tangan

## 정답 유형별 놓침 (FN) 상위
- location-GPE: 12건 (예: 'U.S .', 'Greek', 'Africa', 'Nordland')
- product-ship: 6건 (예: "MV `` Derbyshire ''", "RMS `` Baltic ''", "RMS `` Titanic ''", "HMHS `` Britannic ''")
- organization-government/governmentagency: 5건 (예: 'Australian Defence Force', 'Zanzibar', 'Tanzania', 'Zanzibar')
- organization-other: 4건 (예: 'Basic Sciences at Norris Cotton Cancer Center', 'Institute for Theoretical Physics in Copenhagen', 'III Corps divisions', 'Producers ’ Guild')
- person-other: 4건 (예: 'Paschal I', 'Pudentiana', 'Praxedes', 'Hardee')
- organization-sportsteam: 3건 (예: 'Columbia game', 'the Gatineau Olympiques', 'Flyers')
- product-car: 3건 (예: "'63–'71 Ford Thunderbird", "'61–'69 Lincoln Continental", "69–'71 Lincoln Continental Mark III")
- organization-religion: 3건 (예: 'Shrine Shinto', 'Shrine Shinto', 'Islam')
- person-politician: 3건 (예: 'Amanullah Khan', 'Obama', 'Fianna Fáil candidate John Ormonde')
- other-astronomything: 2건 (예: 'H II', 'protostar')
- product-other: 2건 (예: 'the Dingo Mini Digger', 'the Dingo Mini Loader')
- art-broadcastprogram: 2건 (예: 'The Tempest on the lake', "Twelfth Night in the Provost 's garden")
- event-other: 2건 (예: 'Tea Party', 'Supernova 2020')
- product-airplane: 2건 (예: 'General Atomics MQ-1 Predator', "Focke Achgelis Fa 223 `` Drache ''")
- other-law: 1건 (예: 'Article 155 of the Spanish Constitution')

## 예측 유형별 오답 (FP) 상위
- location-GPE: 14건 (예: 'East Africa', 'Nordland county', 'Marquette County ,', 'Spaniards')
- product-ship: 7건 (예: 'RMS `` Lusitania', 'MV `` Derbyshire', 'RMS `` Titanic', 'HMHS `` Britannic')
- organization-government/governmentagency: 5건 (예: 'U.S . Government', 'Enterprise , Trade and Employment', 'Comptroller and Auditor General', 'Australian Defence Force .')
- art-writtenart: 5건 (예: 'Twelfth Night', 'The Tempest', 'Constitution of Atomic Nuclei and Radioactivity', 'Why Tanganyika united with Zanzibar to form Tanzania')
- organization-sportsteam: 4건 (예: 'Columbia', 'Gatineau Olympiques', 'Philadelphia Flyers', 'Indian Team')
- event-other: 4건 (예: 'Republic Day', 'Supernova 2020 ``', 'Swindon 175', 'Zanzibar revolution')
- person-politician: 4건 (예: 'King Amanullah Khan', 'President Obama', 'Epaminondas', 'John Ormonde')
- organization-company: 4건 (예: 'Graham-Paige Motors Corp.', "Harvey 's", "Hardee 's", 'General Atomics')
- product-other: 3건 (예: 'Dingo Mini Loader', 'Dingo Mini Digger', 'iTunes LPs')
- location-bodiesofwater: 3건 (예: 'Lakes', 'Koyukuk', 'Kanuti')
- product-car: 3건 (예: 'Lincoln Continental', 'Lincoln Continental Mark III', 'Ford Thunderbird')
- location-other: 3건 (예: 'Americas', 'Far East', 'Jiu Valley')
- organization-politicalparty: 3건 (예: 'Republicans', 'Tea Party movement', 'Fianna Fáil')
- product-airplane: 3건 (예: 'Mig-17', 'MQ-1 Predator', 'Focke Achgelis Fa 223')
- other-law: 2건 (예: 'Spanish Constitution', 'Shinto Directive')
