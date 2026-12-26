"""Made-up documents in different styles, and every private word in them. For test_privacy.py.

The rules missed 23 of the first 51 words, so they were changed. The numbers that count are
those of documents the rules had never seen: 35 of 41, and then 27 of 32 were hidden.
"""

# name: (text, words that must be hidden, words we know are still missed)
DOCUMENTS = {
    'letter': (
        """Dear Sir or Madam,
My name is Priya Raman and I run Golden Harvest Foods with my brother Arjun. We want to borrow HK$2,500,000.
You can reach me on 9123 4567 or priya.raman@goldenharvest.hk. My husband, David O'Connor, will act as guarantor.
Our accountant is Mrs Fiona MacLeod of Tate & Sons. Our main buyer is Wellcome.
Our shop is at 12 Nathan Road, Tsim Sha Tsui, Kowloon. HKID: K123456(7).
Yours faithfully, Priya Raman""",
        ['Priya Raman', 'Golden Harvest', 'Arjun', '9123 4567', 'priya.raman@goldenharvest.hk', "O'Connor", 'MacLeod', 'Tate & Sons', 'Wellcome', '12 Nathan Road', 'K123456(7)'],
        [],
    ),
    'form': (
        """Applicant: Sunrise Medical Devices Co., Ltd.
Trading name | SunMed
Business registration no. 61234567-000-03-26-8
Director | Zhang Wei
Director | WONG KA MING
Company secretary | Lam, Peter
Bank account 012-345-678901-2 with Hang Seng Bank
Contact person: Emily Tsang Tel 2345 6789
Revenue 45,200 41,800
Loan HK$8,000 thousand over 5 years at 6.25%""",
        ['Sunrise Medical', 'SunMed', '61234567', 'Zhang Wei', 'WONG KA MING', 'Lam, Peter', '012-345-678901-2', 'Hang Seng Bank', 'Emily Tsang', '2345 6789'],
        [],
    ),
    'accounts': (
        """NOTES TO THE FINANCIAL STATEMENTS
28. RELATED PARTY TRANSACTIONS
During the year the Group sold goods of HK$3,410,000 to Pacific Crown Shipping S.A., in which Mr. Alexander Petrov, a director, holds 40%.
Amounts due from Ms Cheung Suk-yee of 1,200 (2025: 900) are unsecured.
A loan of HK$20 million from DBS Bank (Hong Kong) Limited is guaranteed by Blue Peak Capital Partners LLP.
The ultimate controlling party is Tan Boon Heng.
KPMG resigned as auditor on 3 May 2026 and Deloitte Touche Tohmatsu was appointed.""",
        ['Pacific Crown', 'Petrov', 'Cheung Suk-yee', 'DBS Bank', 'Blue Peak', 'Tan Boon Heng', 'KPMG', 'Deloitte'],
        [],
    ),
    'chinese': (
        """貸款申請書
申請人：東昇食品貿易有限公司
董事：陳大文
董事：李小玲
擔保人：黃志強先生
地址：九龍觀塘道123號5樓
電話：2789 1234
本公司向恒生銀行有限公司借款港幣5,000,000元。
截至2026年3月31日，收入為45,200千港元。
主要客戶為永豐超級市場有限公司，佔收入32%。""",
        ['東昇食品', '陳大文', '李小玲', '黃志強', '觀塘道123號', '2789 1234', '恒生銀行', '永豐超級市場'],
        [],
    ),
    'announcement': (
        """VOLUNTARY ANNOUNCEMENT
BRIGHT OCEAN TECHNOLOGY GROUP LIMITED
(Incorporated in the Cayman Islands with limited liability) (Stock Code: 1234)
The board of Bright Ocean announces that Dr. Kwok Mei Ling, Grace has resigned as chief financial officer.
Mr. Chan has been appointed in her place. Bright Ocean supplies parts to Apple and Samsung.
By order of the Board, Ng Chi Fai, Chairman. Hong Kong, 26 December 2026""",
        ['BRIGHT OCEAN', 'Kwok Mei Ling', 'Grace', 'Mr. Chan', '1234', 'Apple', 'Samsung', 'Ng Chi Fai'],
        [],
    ),
    'cv': (
        """Curriculum vitae of the managing director
Jonathan Lee founded Lee's Bakery in 2009. Before that he worked at HSBC and Goldman Sachs.
He is married to Sarah Lee. His partner in the business is Mohammed Al-Farsi.
Profit rose from 1,240 to 1,980.""",
        ['Jonathan Lee', "Lee's Bakery", 'HSBC', 'Goldman Sachs', 'Sarah Lee', 'Al-Farsi'],
        [],
    ),
    'email': (
        """From: Mei Lin Hoffmann <mei@northwind.example>
Hi Thomas, following our call with Kenneth, Orchid Bay Seafood wants HK$3 million for a cold store in Aberdeen.
Its landlord is Sino Land. Its three largest buyers are ParknShop, Maxim's and the Peninsula Hotel.
Rebecca from Ernst & Young is checking the numbers. Best, Mei Lin""",
        ['Mei Lin Hoffmann', 'mei@northwind.example', 'Thomas', 'Kenneth', 'Orchid Bay', 'Sino Land', 'ParknShop', "Maxim's", 'Peninsula Hotel', 'Rebecca', 'Ernst & Young'],
        [],
    ),
    'mainland': (
        """LOAN APPLICATION
Borrower: Shenzhen Hongtu Precision Machinery Co., Ltd (the "Borrower")
Legal representative: Liu Yang. General manager: Wang Xiaoming
Unified social credit code 91440300MA5F1234XG
Turnover RMB 88,200 thousand; net profit RMB 4,120 thousand; borrowings RMB 31,000 thousand
Lenders: ICBC Shenzhen Futian Branch; China Merchants Bank
Security: machinery at Longhua plant. Largest customer: BYD (38% of sales)""",
        ['Shenzhen Hongtu', 'Liu Yang', 'Wang Xiaoming', '91440300MA5F1234XG', 'ICBC', 'Futian', 'China Merchants', 'Longhua', 'BYD'],
        [],
    ),
    'minutes': (
        """Minutes of the credit committee, 4 December 2026
Present: A. Fernandez (chair), Lok Yiu-ming, Ms. Tran Thi Mai
The committee discussed Everbright Laundry. Fernandez asked why sales to Cathay fell by 18%.
Lok said that Hutchison had cancelled its order. The company owes HK$6.2 million to its founder, old Mr Ip.""",
        ['Fernandez', 'Lok Yiu-ming', 'Tran Thi Mai', 'Everbright Laundry', 'Cathay', 'Lok', 'Hutchison', 'Mr Ip'],
        [],
    ),
    'tradchinese': (
        """信貸備忘錄
借款人為金豐紡織集團，主席周美珍女士持有60%股權。
核數師：羅兵咸永道會計師事務所
貸款銀行：中國銀行（香港）有限公司，貸款餘額為12,300千港元。
主要供應商為寶源布廠。聯絡人：何俊傑，手機 6123 4567，電郵 kit@kamfung.example""",
        ['金豐紡織', '周美珍', '羅兵咸永道', '中國銀行', '寶源布廠', '何俊傑', '6123 4567', 'kit@kamfung.example'],
        [],
    ),
    'plain': (
        """the borrower, bamboo garden restaurant, is owned by simon and his wife. They bank with Citi.
TOTAL ASSETS 12,400 11,900
Trade receivables from Marriott 2,300 1,100
Signed: S. K. Venkatesh, 7 July 2026""",
        ['Citi', 'Marriott', 'Venkatesh'],
        ['bamboo garden', 'simon'],
    ),
    'factoring': (
        """FACTORING FACILITY REQUEST
Client: Tsuen Wan Dyeing & Finishing Works Ltd.
Managing director Eunice Poon-Ramsay asks for HK$12 million against invoices to Marks & Spencer, Uniqlo and Giordano.
Invoices are insured by Euler Hermes. The warehouse is leased from the Kerry family.
Overdue more than 90 days: HK$1,870,000 (Bossini).
Questions to e.ramsay@twdyeing.example or +852 6677 8899.""",
        ['Tsuen Wan Dyeing', 'Eunice Poon-Ramsay', 'Marks & Spencer', 'Uniqlo', 'Giordano', 'Euler Hermes', 'Kerry', 'Bossini', 'e.ramsay@twdyeing.example', '6677 8899'],
        [],
    ),
    'valuation': (
        """Valuation summary
The property at Flat B, 18/F, Parc Oasis, Yau Yat Chuen was valued by Knight Frank at HK$14,800,000 on 30 June 2026.
It is owned by Dominic Szeto and his sister Winnie. Standard Chartered holds a first mortgage of HK$6,200,000.
The tenant, a branch of Watsons, pays HK$38,000 a month.""",
        ['Parc Oasis', 'Yau Yat Chuen', 'Knight Frank', 'Dominic Szeto', 'Winnie', 'Watsons'],
        ['Standard Chartered'],
    ),
    'risk': (
        """KEY RISKS
Supplier concentration: Foxconn made 61% of purchases in 2026 (2025: 48%).
Litigation: a former employee, Gurpreet Singh, claims HK$450,000 at the Labour Tribunal.
Refinancing: the revolving loan from Mizuho falls due on 1 March 2027.
Management: founder Oscar de la Cruz plans to retire. No successor was named.""",
        ['Foxconn', 'Gurpreet Singh', 'Mizuho', 'Oscar de la Cruz'],
        [],
    ),
    'zh': (
        """業務計劃
本公司由林子健及其妻子張慧敏於2015年創立，主要從事海味批發。
主要客戶包括百佳超級市場及惠康。
本公司於匯豐銀行持有貸款8,500千港元，由林子健先生個人擔保。""",
        ['林子健', '百佳', '匯豐'],
        ['張慧敏', '惠康'],
    ),
    'table': (
        """Name | Role | Shares held | Mobile
Siobhan Murphy | Director | 1,200,000 | 5432 1098
Hiroshi Nakamura | Director | 800,000 | 9876 5432
Total | | 2,000,000 |
Prepared for Fubon Bank by Mazars""",
        ['Siobhan Murphy', '5432 1098', 'Hiroshi Nakamura', '9876 5432', 'Fubon', 'Mazars'],
        [],
    ),
}
