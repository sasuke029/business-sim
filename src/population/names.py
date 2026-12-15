"""First names for agents, chosen by code rather than by the language model.

Why: when the model picks names, a small model repeats a few favourites
(Karen in prompt v2) or, when told which names to avoid, drifts into invented
look-alikes (86 cards named "Kymir" in prompt v3). Choosing the name here means
it always fits the agent's background, sex and age, and no name can run away.

How a name is chosen (all ASSUMPTIONS, stated here and in the README):
- Anglo-Celtic and Aboriginal Australian agents draw from Australian name
  pools for their birth era: born before about 1962 (65+), about 1962-1991
  (35-64), or after (15-34). Irish, Scottish and Welsh backgrounds sometimes
  get a name from that heritage instead (HERITAGE_EXTRA_SHARE).
- Other backgrounds draw from a heritage pool. Many people with a migrant
  background have an English first name, more so in later generations, so
  the heritage pool is used with probability HERITAGE_SHARE[generation]
  (lower for some East Asian groups among migrants, where adopting an English
  name is common); otherwise the Australian era pool is used.
- Within each pool, names are dealt like cards from a shuffled deck: every name
  is used once before any is used twice.
- Pools are short lists of common names, not frequency-weighted census name
  data, so rare and very common names come up equally often.
"""
import numpy as np
import pandas as pd

SEED = 1788

ERA = {"15-19": "young", "20-24": "young", "25-34": "young", "35-44": "middle", "45-54": "middle",
       "55-64": "middle", "65-74": "older", "75-84": "older", "85+": "older"}

AUSTRALIAN = {
    ("older", "female"): "Margaret Patricia Barbara Dorothy Joan Elizabeth Judith Helen Shirley Valerie Beverley "
                         "Jennifer Carol Susan Robyn Kathleen Maureen Lorraine Gwen Noelle Pamela Janet Lynette "
                         "Christine Marion Joy Gail Rosemary Elaine Wendy Jean Coral Heather Denise Glenda",
    ("older", "male"): "John Robert Peter William David Kevin Brian Ronald Graham Barry Kenneth Allan Raymond "
                       "Colin Geoffrey Keith Neville Douglas Trevor Ian Malcolm Terence Gregory Bruce Donald "
                       "Leslie Frank Bill Max Ross Warren Lindsay Noel Murray Stuart",
    ("middle", "female"): "Michelle Lisa Karen Kylie Nicole Sarah Rebecca Melissa Kelly Amanda Angela Tracey "
                          "Belinda Leanne Natalie Joanne Renee Narelle Kristy Danielle Rachel Catherine Simone "
                          "Fiona Jodie Sharon Deborah Julie Tanya Emma Kate Megan Alison Vanessa Bronwyn",
    ("middle", "male"): "Matthew Andrew Michael Jason Scott Darren Paul Craig Shane Mark Anthony Daniel "
                        "Stephen Brett Adam Benjamin Luke Nathan Glenn Wayne Troy Dean Justin Christopher "
                        "Simon Timothy Damien Cameron Rodney Aaron Grant Jamie Todd Bradley Steven",
    ("young", "female"): "Chloe Emily Jessica Olivia Sophie Grace Ella Mia Charlotte Hannah Georgia Isabella "
                         "Lily Ruby Zoe Amelia Madison Sienna Jasmine Tahlia Brooke Eliza Holly Maddison Isla "
                         "Lucy Abbey Caitlin Bianca Jade Matilda Phoebe Stephanie Courtney Ashleigh",
    ("young", "male"): "Joshua Jack Liam Thomas Lachlan Ethan Noah Riley Cooper Jake Mitchell James Ryan "
                       "Harrison Oliver Lucas Samuel Jayden Blake Connor Hayden Dylan Kyle Zac Max Tyler "
                       "Brodie Callum Isaac Jordan Nicholas Alexander Hamish Patrick Declan",
}

# extra names for Irish, Scottish and Welsh heritage, any era
HERITAGE_EXTRA = {
    "irish": ("Siobhan Ciara Niamh Aoife Bridget Maeve Roisin Sinead Orla Deirdre",
              "Sean Declan Liam Patrick Cormac Eoin Ciaran Brendan Darragh Fergus"),
    "scottish": ("Fiona Kirsty Morag Isla Eilidh Catriona Shona Ailsa Iona Mhairi",
                 "Hamish Callum Angus Iain Alasdair Euan Fraser Ewan Duncan Lachlan"),
    "welsh": ("Bethan Ffion Megan Carys Rhiannon Seren Cerys Gwen Nia Eira",
              "Rhys Gareth Owen Dylan Evan Gethin Huw Iwan Emyr Dafydd"),
}
HERITAGE_EXTRA_SHARE = 0.3

# heritage pools: background -> (female names, male names)
HERITAGE = {
    "chinese": ("Mei Xiaoling Jing Hui Yan Lina Ying Wen Qing Fang Lan Xue Ling Yuting Jiayi Shuting "
                "Xinyi Zhen Hong Min Ruoxi Siyu Xiaomei Jiali",
                "Wei Jun Ming Hao Jian Lei Tao Bo Peng Gang Yong Hui Zhiwei Jiahao Haoran Zihan Yuxuan Kai "
                "Chen Long Feng Qiang Jie Xin Dong"),
    "indian": ("Priya Anjali Pooja Neha Divya Kavya Shreya Deepa Lakshmi Sunita Meera Ananya Ritu Swati "
               "Harpreet Jaspreet Nisha Rani Aarti Sneha Gurpreet Shalini Simran Asha",
               "Rahul Amit Arjun Vikram Rohan Sanjay Rajesh Arun Karan Aditya Manoj Suresh Harpreet "
               "Gurpreet Deepak Nikhil Ravi Ankit Vivek Sandeep Amandeep Pranav Mohit Ajay"),
    "vietnamese": ("Linh Huong Thao Lan Mai Ngoc Trang Hanh Phuong Thuy Nhung Hoa Tuyet Anh Diep Yen "
                   "Thu Van Hien Quynh",
                   "Minh Tuan Duc Hung Long Nam Thanh Quang Dung Huy Khanh Phuc Son Vinh Tri Bao Hieu Hai "
                   "Kiet Thinh"),
    "filipino": ("Maria Ana Grace Joy Kristine Rowena Marites Lourdes Jocelyn Rosalie Cristina Angelica "
                 "Jasmine Charmaine Precious Mylene Rhea Liza Divina Princess",
                 "Jose Mark Ramon Rodel Jerome Juan Paolo Carlo Miguel Ronaldo Arnel Jun Marvin Christian "
                 "Rommel Noel Jayson Edwin Dante Ariel"),
    "lebanese": ("Rania Maya Nadine Layla Rita Mariam Zeinab Fatima Hiba Joumana Nour Carla Yasmin Rana "
                 "Sara Lina Dalia Mona Grace Hala",
                 "Elias Georges Charbel Mohamed Ahmad Ali Hussein Joseph Tony Antoine Khaled Bilal Omar Fadi "
                 "Rami Samir Michael Tarek Walid Jad"),
    "italian": ("Maria Giulia Francesca Rosa Lucia Anna Giovanna Teresa Carmela Concetta Angela Antonella "
                "Chiara Elena Sofia Valentina Alessandra Rita Paola Silvana",
                "Giuseppe Antonio Giovanni Salvatore Marco Luca Francesco Vincenzo Mario Angelo Domenico "
                "Pasquale Alessandro Matteo Stefano Roberto Carlo Paolo Enzo Sergio"),
    "greek": ("Maria Eleni Georgia Katerina Despina Sophia Anastasia Vasiliki Dimitra Paraskevi Christina "
              "Angeliki Stavroula Ioanna Effie Voula Athena Irene Zoe Kalliopi",
              "Nick George Con John Peter Dimitri Nikos Kostas Giorgos Vasilis Christos Spiros Yianni "
              "Stavros Michael Theo Andreas Manolis Jim Steve"),
    "korean": ("Ji-woo Min-ji Seo-yeon Ji-hye Eun-ji Hye-jin Su-bin Ye-jin Yuna Soo-jin Jiyoung Hana "
               "Mi-rae Da-eun Seung-hee",
               "Min-jun Ji-hoon Hyun-woo Seung-ho Joon-young Dong-hyun Sung-min Jae-won Tae-yang Woo-jin "
               "Jin-ho Kyung-soo Sang-woo Do-hyun Ho-jin"),
    "japanese": ("Yuki Aiko Haruka Sakura Mai Yui Keiko Naomi Emi Rina", "Hiroshi Kenji Takeshi Yuto Daiki "
                 "Haruto Kenta Ryo Satoshi Shota"),
    "nepalese": ("Sita Gita Anisha Sabina Pratiksha Asmita Sushma Bimala Rojina Manisha Srijana Puja Sarita "
                 "Kabita Nirmala Shristi",
                 "Bikash Suman Rajan Sujan Prakash Ramesh Bishal Santosh Dipesh Anish Roshan Sagar Krishna "
                 "Nabin Bibek Saroj"),
    "german": ("Ursula Ingrid Heidi Petra Sabine Monika Gisela Katrin Anja Brigitte Helga Renate",
               "Hans Klaus Jurgen Wolfgang Dieter Stefan Thomas Michael Uwe Helmut Werner Karl"),
    "dutch": ("Anneke Ingrid Marijke Els Wilma Joke Petra Saskia Annelies Femke",
              "Jan Pieter Hendrik Willem Joost Dirk Bram Kees Ruud Gerrit"),
    "maltese": ("Carmen Doris Josephine Rita Mary Grace Marlene Antoinette Rose Connie",
                "Joseph Charles Paul Anthony Carmel Emanuel Saviour Raymond George Mario"),
    "croatian": ("Ana Marija Ivana Katarina Mira Snjezana Vesna Jelena Nada Branka",
                 "Ivan Josip Tomislav Marko Ante Stjepan Zoran Branko Drago Mladen"),
    "polish": ("Agnieszka Katarzyna Malgorzata Anna Joanna Ewa Krystyna Barbara Wiktoria Zofia",
               "Piotr Krzysztof Tomasz Andrzej Marek Pawel Jan Stanislaw Michal Wojciech"),
    "macedonian": ("Vesna Snezana Marija Biljana Lidija Elena Slavica Gordana Jasmina Ljubica",
                   "Goran Zoran Dragan Nikola Aleksandar Blagoja Trajce Vlado Kiril Done"),
    "serbian": ("Jelena Milica Dragana Snezana Vesna Ivana Gordana Tanja", "Dragan Milan Nenad Zoran Goran "
                "Nikola Stefan Branko"),
    "bosnian": ("Amra Lejla Selma Emina Aida Jasmina Mirsada Sanela", "Emir Adnan Mirza Haris Senad Kemal "
                "Edin Amir"),
    "russian": ("Olga Natalia Elena Svetlana Irina Tatiana Anastasia Ekaterina Yulia Marina",
                "Sergei Alexei Dmitri Andrei Ivan Mikhail Vladimir Nikolai Pavel Yuri"),
    "hungarian": ("Zsuzsanna Katalin Eva Ildiko Erzsebet Agnes Judit Marta", "Laszlo Istvan Zoltan Gabor "
                  "Peter Ferenc Tamas Attila"),
    "french": ("Camille Isabelle Sophie Claire Amelie Juliette Nathalie Celine", "Pierre Jean Louis Nicolas "
               "Julien Antoine Mathieu Olivier"),
    "spanish": ("Carmen Lucia Elena Isabel Pilar Ana Marta Rocio", "Javier Carlos Miguel Pablo Alejandro "
                "Diego Sergio Antonio"),
    "iraqi": ("Zainab Fatima Noor Maryam Rana Huda Nadia Shatha Ninva Mariam Sarah Rasha Layla Hala",
              "Ali Mohammed Hussein Ahmed Mustafa Omar Haider Karrar Ninos Ashur Sargon Rami Yousif Ammar"),
    "iranian": ("Maryam Fatemeh Zahra Sara Narges Shirin Leila Mina Parisa Niloufar Azadeh Roya",
                "Reza Ali Mohammad Hossein Amir Mehdi Hamid Saeed Behnam Arash Kian Babak"),
    "egyptian": ("Mariam Nour Hana Mona Dina Rania Christine Marina Yasmin Salma",
                 "Mina Ahmed Mohamed Mark Bishoy Karim Youssef Peter Amir Hany"),
    "turkish": ("Ayse Fatma Elif Zeynep Emine Hatice Merve Selin", "Mehmet Mustafa Ahmet Ali Hasan Murat "
                "Emre Burak"),
    "afghan": ("Fatima Maryam Zahra Farzana Nazia Marzia Shabnam Habiba", "Mohammad Ahmad Abdul Hamid "
               "Ali Sayed Mustafa Hussain"),
    "sri_lankan": ("Dilani Nirosha Chamari Tharushi Kavindi Shanthi Priyanka Anusha Nirmala Tharshini",
                   "Nuwan Chaminda Kasun Ruwan Dinesh Pradeep Sanjeewa Tharindu Suresh Kumar"),
    "bangladeshi": ("Nusrat Farzana Sharmin Tasnim Sadia Fahmida Nasrin Rumana Taslima Mahmuda",
                    "Rahim Karim Tanvir Rafiq Imran Shahid Mahmud Nazmul Arif Sohel"),
    "pakistani": ("Ayesha Fatima Sana Hira Mehwish Saima Rabia Zainab Amna Nida",
                  "Muhammad Ahmed Ali Usman Bilal Hamza Imran Faisal Asad Zubair"),
    "thai": ("Siriporn Nattaya Pimchanok Kanya Malee Sasithorn Wanida Achara", "Somchai Anan Kittisak "
             "Prasert Chaiwat Narong Somsak Thanawat"),
    "indonesian": ("Siti Dewi Putri Ayu Rina Indah Sri Wulan", "Budi Agus Andi Hendra Rizky Dedi Eko Arif"),
    "malaysian": ("Nur Aisyah Siti Meiling Priya Huimin Farah Yasmin", "Ahmad Muhammad Hafiz Weijie "
                  "Kumar Faizal Junhao Azman"),
    "cambodian": ("Sokha Chanthy Srey Bopha Sophea Dara Maly Kanha", "Sokha Vuthy Rithy Dara Sopheak "
                  "Visal Pheakdey Chann"),
    "burmese": ("Thida Aye Su Nandar Hnin Khin May", "Aung Kyaw Min Zaw Htet Naing Tun"),
    "samoan": ("Mele Losa Sina Talia Malia Fetu Lagi Ana", "Tavita Sione Ioane Pita Iosefa Mose Fa'amoe "
               "Lui"),
    "maori": ("Aroha Mere Kiri Hine Moana Ngaio Tui Anahera", "Tane Wiremu Rawiri Hemi Nikau Tama Mikaere "
              "Tipene"),
    "fijian": ("Salote Mereoni Litia Ana Shalini Priya Sunita Asha", "Josefa Sakiusa Viliame Ratu Ravinesh "
               "Sanjay Rohit Vijay"),
    "papua_new_guinean": ("Grace Mary Joyce Ruth Agnes Esther", "Peter John Kila Bomai Moses Isaac"),
    "brazilian": ("Ana Juliana Fernanda Camila Beatriz Larissa", "Lucas Rafael Gabriel Thiago Felipe "
                  "Matheus"),
    "chilean": ("Valentina Catalina Francisca Javiera Constanza Camila", "Matias Sebastian Felipe Cristobal "
                "Nicolas Ignacio"),
    "mauritian": ("Anisha Priya Marie Nadia Kavita Sandrine", "Rajesh Jean Vikash Kevin Anil Yannick"),
}
# backgrounds that share another's pool
HERITAGE["taiwanese"] = HERITAGE["chinese"]
HERITAGE["singaporean"] = HERITAGE["chinese"]

ANGLO = {"australian", "english", "irish", "scottish", "welsh", "new_zealander", "american", "canadian",
         "south_african", "zimbabwean", "aboriginal_australian"}

# chance of a heritage name (rather than an Australian one), by generation      ASSUMPTION
HERITAGE_SHARE = {"first": 0.95, "second": 0.6, "third_plus": 0.25}
HERITAGE_SHARE_FIRST_GEN = {"chinese": 0.7, "taiwanese": 0.7, "korean": 0.75, "vietnamese": 0.85,
                            "singaporean": 0.6, "malaysian": 0.7}


def _split(names) -> list:
    return list(dict.fromkeys(names.split()))      # keep order, drop accidental duplicates


def pool_for(background: str, sex: str, era: str, generation: str, rng) -> tuple:
    """Which pool this agent's name comes from: (pool key, list of names)."""
    aus = ("aus", era, sex), _split(AUSTRALIAN[(era, sex)])
    if background in HERITAGE_EXTRA and rng.random() < HERITAGE_EXTRA_SHARE:
        female, male = HERITAGE_EXTRA[background]
        return ("extra", background, sex), _split(female if sex == "female" else male)
    if background in ANGLO or background not in HERITAGE and background != "other_overseas":
        return aus
    if background == "other_overseas":
        key = sorted(HERITAGE)[rng.integers(len(HERITAGE))]
        if rng.random() < 0.3:
            return aus
    else:
        key = background
        share = HERITAGE_SHARE_FIRST_GEN.get(key, HERITAGE_SHARE["first"]) if generation == "first" \
            else HERITAGE_SHARE[generation]
        if rng.random() >= share:
            return aus
    female, male = HERITAGE[key]
    return ("heritage", key, sex), _split(female if sex == "female" else male)


def add_names(agents: pd.DataFrame, seed: int = SEED) -> pd.DataFrame:
    """Add a `first_name` column. Names are dealt from a shuffled deck per pool."""
    rng = np.random.default_rng(seed)
    out = agents.drop(columns=["first_name"], errors="ignore").copy()
    decks = {}
    names = []
    for row in out.itertuples(index=False):
        key, pool = pool_for(row.cultural_background, row.sex, ERA[row.age], row.generation, rng)
        if not decks.get(key):
            decks[key] = list(rng.permutation(pool))
        names.append(decks[key].pop())
    out["first_name"] = names
    return out
