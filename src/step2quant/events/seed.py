"""Curated structural market events for the market-events timeline."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from step2quant.core.models import EventAsset, MarketEvent

STRUCTURAL_MARKET_EVENT_SEEDS = [
    {
        "event_date": date(2008, 10, 31),
        "title": "Bitcoin white paper released",
        "summary": (
            "Satoshi Nakamoto released the Bitcoin white paper, defining the original "
            "peer-to-peer electronic cash design."
        ),
        "event_type": "protocol",
        "region": "Global",
        "asset_classes": ["crypto"],
        "impact_direction": "bullish",
        "regime_score": 5,
        "source_urls": ["https://bitcoin.org/bitcoin.pdf"],
        "notes": (
            "Impact score 5: this created the reference design for a scarce, "
            "permissionless crypto asset. The market did not yet exist, but every "
            "later BTC-linked asset depends on this state transition."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "underlying",
            },
        ],
    },
    {
        "event_date": date(2009, 1, 3),
        "title": "Bitcoin genesis block mined",
        "summary": (
            "The Bitcoin network began producing blocks, turning the white paper "
            "into a live monetary network."
        ),
        "event_type": "protocol",
        "region": "Global",
        "asset_classes": ["crypto"],
        "impact_direction": "bullish",
        "regime_score": 5,
        "source_urls": [
            "https://mempool.space/block/000000000019d6689c085ae165831e93"
            "4ff763ae46a2a6c172b3f1b60a8ce26f"
        ],
        "notes": (
            "Impact score 5: the network became operational and the ledger history "
            "became practically irreversible."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "underlying",
            },
        ],
    },
    {
        "event_date": date(2013, 12, 5),
        "title": "China restricts financial institutions from bitcoin business",
        "summary": (
            "Chinese authorities framed bitcoin as a specific virtual commodity and "
            "barred financial and payment institutions from bitcoin-related business."
        ),
        "event_type": "regulation",
        "region": "CN",
        "asset_classes": ["crypto", "cn_equity"],
        "impact_direction": "bearish",
        "regime_score": 4,
        "source_urls": [
            "https://www.cs.com.cn/xwzx/jr/201312/t20131205_4234715.html",
            "https://www.csrc.gov.cn/csrc/c100028/c7614320/content.shtml",
        ],
        "notes": (
            "Impact score 4: it did not ban individual ownership, but it removed "
            "regulated mainland financial rails and set the long-term China policy "
            "direction for crypto trading."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "underlying",
            },
            {
                "symbol": "CN_BLOCKCHAIN_POLICY_BASKET",
                "market": "CN",
                "asset_name": "Mainland blockchain and fintech policy basket",
                "asset_class": "cn_equity",
                "relationship": "policy_sensitive",
            },
        ],
    },
    {
        "event_date": date(2014, 3, 25),
        "title": "IRS treats convertible virtual currency as property",
        "summary": (
            "IRS Notice 2014-21 applied general tax principles to convertible virtual currency."
        ),
        "event_type": "tax",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "mixed",
        "regime_score": 3,
        "source_urls": ["https://www.irs.gov/pub/irs-drop/n-14-21.pdf"],
        "notes": (
            "Impact score 3: important for tax compliance and institutional handling, "
            "but it did not by itself create a new trading channel."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "tax_subject",
            },
        ],
    },
    {
        "event_date": date(2015, 9, 17),
        "title": "CFTC defines virtual currencies as commodities in Coinflip order",
        "summary": (
            "The CFTC settled its Coinflip enforcement action and treated bitcoin and "
            "other virtual currencies as commodities under the Commodity Exchange Act."
        ),
        "event_type": "regulation",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "mixed",
        "regime_score": 4,
        "source_urls": [
            "https://www.cftc.gov/PressRoom/PressReleases/7231-15",
            "https://www.cftc.gov/sites/default/files/idc/groups/public/%40lrenforcementactions/"
            "documents/legalpleading/enfcoinfliprorder09172015.pdf",
        ],
        "notes": (
            "Impact score 4: this established a durable U.S. commodities-law path for "
            "crypto derivatives, though spot-market treatment remained unresolved."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "commodity_reference",
            },
        ],
    },
    {
        "event_date": date(2017, 9, 4),
        "title": "China bans ICO financing",
        "summary": (
            "Seven Chinese regulators ordered token financing activity to stop "
            "and tightened exchange-platform controls."
        ),
        "event_type": "regulation",
        "region": "CN",
        "asset_classes": ["crypto", "cn_equity"],
        "impact_direction": "bearish",
        "regime_score": 5,
        "source_urls": [
            "https://www.iosco.org/library/ico-statements/China%20-%20CSRC%20et%20al%20-%20"
            "%E5%85%B3%E4%BA%8E%E9%98%B2%E8%8C%83%E4%BB%A3%E5%B8%81%E5%8F%91%E8%A1%8C"
            "%E8%9E%8D%E8%B5%84%E9%A3%8E%E9%99%A9%E7%9A%84%E5%85%AC%E5%91%8A.pdf"
        ],
        "notes": (
            "Impact score 5: the mainland public-token financing model was stopped, "
            "and domestic exchange infrastructure moved offshore."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "risk_asset",
            },
            {
                "symbol": "ETH",
                "market": "CRYPTO",
                "asset_name": "Ether",
                "asset_class": "crypto",
                "relationship": "ico_platform",
            },
            {
                "symbol": "CN_BLOCKCHAIN_POLICY_BASKET",
                "market": "CN",
                "asset_name": "Mainland blockchain and fintech policy basket",
                "asset_class": "cn_equity",
                "relationship": "policy_sensitive",
            },
        ],
    },
    {
        "event_date": date(2017, 12, 1),
        "title": "CFTC accepts bitcoin futures self-certifications",
        "summary": (
            "CME, CFE and Cantor self-certified bitcoin futures or options "
            "products under CFTC oversight."
        ),
        "event_type": "market_structure",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "source_urls": [
            "https://www.cftc.gov/PressRoom/PressReleases/7654-17",
            "https://www.cmegroup.com/media-room/press-releases/2017/12/01/"
            "cme_group_self-certifiesbitcoinfuturestolaunchdec18.html",
        ],
        "notes": (
            "Impact score 4: regulated derivatives created institutional hedging and "
            "price-discovery rails, while leverage also increased two-way volatility."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "futures_underlying",
            },
            {
                "symbol": "CME",
                "market": "US",
                "asset_name": "CME Group",
                "asset_class": "us_equity",
                "relationship": "exchange",
            },
        ],
    },
    {
        "event_date": date(2020, 7, 22),
        "title": "OCC permits national banks to custody cryptocurrency",
        "summary": (
            "OCC Interpretive Letter 1170 concluded that national banks may "
            "provide cryptocurrency custody services."
        ),
        "event_type": "regulation",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 3,
        "source_urls": [
            "https://www.occ.gov/topics/charters-and-licensing/interpretations-and-decisions/"
            "2020/int1170.pdf"
        ],
        "notes": (
            "Impact score 3: it lowered bank-custody uncertainty but adoption still "
            "depended on bank risk appetite and later supervisory posture."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "custody_asset",
            },
            {
                "symbol": "US_BANK_CRYPTO_CUSTODY_BASKET",
                "market": "US",
                "asset_name": "U.S. bank crypto custody basket",
                "asset_class": "us_equity",
                "relationship": "custody_channel",
            },
        ],
    },
    {
        "event_date": date(2021, 2, 8),
        "title": "Tesla discloses bitcoin treasury allocation",
        "summary": (
            "Tesla disclosed a bitcoin purchase in its annual report, making "
            "corporate-treasury adoption a listed-equity factor."
        ),
        "event_type": "corporate",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 3,
        "source_urls": [
            "https://www.sec.gov/Archives/edgar/data/1318605/000156459021004599/"
            "tsla-10k_20201231.htm"
        ],
        "notes": (
            "Impact score 3: it changed the listed-company treasury narrative, but the "
            "effect was company-specific and later reversible."
        ),
        "assets": [
            {
                "symbol": "TSLA",
                "market": "US",
                "asset_name": "Tesla",
                "asset_class": "us_equity",
                "relationship": "corporate_treasury",
            },
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "treasury_asset",
            },
        ],
    },
    {
        "event_date": date(2021, 4, 14),
        "title": "Coinbase direct listing begins trading",
        "summary": (
            "Coinbase listed on Nasdaq, giving public-equity investors a direct "
            "liquid proxy for crypto exchange economics."
        ),
        "event_type": "listing",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 3,
        "source_urls": [
            "https://investor.coinbase.com/news/news-details/2021/Coinbase-Announces-Effectiveness-"
            "of-Registration-Statement-and-Anticipated-Listing-Date-of-its-Class-A-Common-Stock-on-"
            "the-Nasdaq-Global-Select-Market/default.aspx",
            "https://www.sec.gov/Archives/edgar/data/1679788/000162828021003168/"
            "coinbaseglobalincs-1.htm",
        ],
        "notes": (
            "Impact score 3: it created a major listed crypto-beta vehicle, but did not "
            "change the legal status of the underlying tokens."
        ),
        "assets": [
            {
                "symbol": "COIN",
                "market": "US",
                "asset_name": "Coinbase",
                "asset_class": "us_equity",
                "relationship": "exchange_equity",
            },
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "volume_driver",
            },
        ],
    },
    {
        "event_date": date(2021, 9, 24),
        "title": "China bans virtual currency trading and mining",
        "summary": (
            "Chinese authorities tightened the nationwide prohibition on virtual-currency "
            "trading activity and separately ordered cleanup of crypto mining."
        ),
        "event_type": "regulation",
        "region": "CN",
        "asset_classes": ["crypto", "cn_equity"],
        "impact_direction": "bearish",
        "regime_score": 5,
        "source_urls": [
            "https://www.spp.gov.cn/spp/zdgz/202109/t20210924_530777.shtml",
            "https://www.ndrc.gov.cn/xxgk/zcfb/tz/202109/t20210924_1297474.html",
            "https://www.safe.gov.cn/big5/big5/www.safe.gov.cn%3A443/safe/2021/0924/19911.html",
        ],
        "notes": (
            "Impact score 5: it made mainland crypto exchange services and mining a "
            "strictly prohibited policy zone, forcing a durable geographic redistribution "
            "of trading access and hashrate."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "trading_and_mining_target",
            },
            {
                "symbol": "ETH",
                "market": "CRYPTO",
                "asset_name": "Ether",
                "asset_class": "crypto",
                "relationship": "trading_target",
            },
            {
                "symbol": "CN_BLOCKCHAIN_POLICY_BASKET",
                "market": "CN",
                "asset_name": "Mainland blockchain and fintech policy basket",
                "asset_class": "cn_equity",
                "relationship": "policy_sensitive",
            },
        ],
    },
    {
        "event_date": date(2021, 10, 19),
        "title": "First U.S. bitcoin-linked ETF begins trading",
        "summary": (
            "ProShares Bitcoin Strategy ETF began trading, giving U.S. brokerage "
            "accounts a futures-based bitcoin ETF route."
        ),
        "event_type": "etf",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 3,
        "source_urls": [
            "https://www.proshares.com/press-releases/proshares-to-launch-the-first.u.s.-bitcoin-"
            "linked-etf-on-october-19",
            "https://www.bis.org/publ/qtrpdf/r_qt2112t.htm",
        ],
        "notes": (
            "Impact score 3: it opened ETF access but through futures rather than spot "
            "bitcoin, so the structural effect was weaker than the 2024 spot approvals."
        ),
        "assets": [
            {
                "symbol": "BITO",
                "market": "US",
                "asset_name": "ProShares Bitcoin Strategy ETF",
                "asset_class": "us_equity",
                "relationship": "futures_etf",
            },
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "futures_underlying",
            },
        ],
    },
    {
        "event_date": date(2022, 3, 9),
        "title": "U.S. executive order launches digital-assets policy review",
        "summary": (
            "Executive Order 14067 directed a whole-of-government review of "
            "digital assets and CBDC policy."
        ),
        "event_type": "policy",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "mixed",
        "regime_score": 3,
        "source_urls": [
            "https://www.whitehouse.gov/briefing-room/presidential-actions/2022/03/09/"
            "executive-order-on-ensuring-responsible-development-of-digital-assets/"
        ],
        "notes": (
            "Impact score 3: it centralized policy work but did not itself legalize or "
            "prohibit a product category."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "policy_subject",
            },
            {
                "symbol": "COIN",
                "market": "US",
                "asset_name": "Coinbase",
                "asset_class": "us_equity",
                "relationship": "regulated_exchange_proxy",
            },
        ],
    },
    {
        "event_date": date(2022, 9, 15),
        "title": "Ethereum completes The Merge",
        "summary": "Ethereum completed its transition from proof of work to proof of stake.",
        "event_type": "protocol",
        "region": "Global",
        "asset_classes": ["crypto"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "source_urls": [
            "https://ethereum.org/roadmap/",
            "https://blog.ethereum.org/2022/08/24/mainnet-merge-announcement",
        ],
        "notes": (
            "Impact score 4: Ethereum's security and issuance model changed in a "
            "non-trivial, hard-to-reverse way, but market impact depended on staking, "
            "L2 adoption and later upgrades."
        ),
        "assets": [
            {
                "symbol": "ETH",
                "market": "CRYPTO",
                "asset_name": "Ether",
                "asset_class": "crypto",
                "relationship": "protocol_asset",
            },
        ],
    },
    {
        "event_date": date(2022, 10, 31),
        "title": "Hong Kong publishes virtual-assets policy statement",
        "summary": (
            "Hong Kong set out a policy stance to develop a regulated virtual-assets ecosystem."
        ),
        "event_type": "policy",
        "region": "HK",
        "asset_classes": ["crypto", "hk_equity"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "source_urls": ["https://www.info.gov.hk/gia/general/202210/31/P2022103000454.htm"],
        "notes": (
            "Impact score 4: this began Hong Kong's regulated VA hub pivot, later "
            "confirmed by licensed trading and spot VA ETF listings."
        ),
        "assets": [
            {
                "symbol": "0388",
                "market": "HK",
                "asset_name": "HKEX",
                "asset_class": "hk_equity",
                "relationship": "market_operator",
            },
            {
                "symbol": "0863",
                "market": "HK",
                "asset_name": "OSL Group",
                "asset_class": "hk_equity",
                "relationship": "licensed_va_platform_proxy",
            },
        ],
    },
    {
        "event_date": date(2022, 11, 11),
        "title": "FTX files for Chapter 11 bankruptcy",
        "summary": (
            "FTX and affiliates filed for Chapter 11, turning exchange "
            "counterparty risk into a central crypto-market factor."
        ),
        "event_type": "credit_event",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bearish",
        "regime_score": 4,
        "source_urls": [
            "https://restructuring.ra.kroll.com/ftx/",
            "https://ofi.la.gov/ftx-files-chapter-11-bankruptcy/",
        ],
        "notes": (
            "Impact score 4: it did not change protocol rules, but it permanently raised "
            "the market's required proof, custody, disclosure and exchange-risk standards."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "risk_asset",
            },
            {
                "symbol": "COIN",
                "market": "US",
                "asset_name": "Coinbase",
                "asset_class": "us_equity",
                "relationship": "regulated_exchange_proxy",
            },
        ],
    },
    {
        "event_date": date(2023, 6, 15),
        "title": "BlackRock files iShares Bitcoin Trust registration statement",
        "summary": (
            "BlackRock's iShares Bitcoin Trust filing accelerated institutional "
            "spot bitcoin ETF expectations."
        ),
        "event_type": "etf",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "source_urls": [
            "https://www.sec.gov/Archives/edgar/data/1980994/000143774923017574/bit20230608_s1.htm"
        ],
        "notes": (
            "Impact score 4: the filing changed approval probabilities and competitive "
            "behavior across issuers, but final state change required SEC approval."
        ),
        "assets": [
            {
                "symbol": "IBIT",
                "market": "US",
                "asset_name": "iShares Bitcoin Trust ETF",
                "asset_class": "us_equity",
                "relationship": "spot_etf_candidate",
            },
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "underlying",
            },
        ],
    },
    {
        "event_date": date(2023, 8, 29),
        "title": "Grayscale wins D.C. Circuit review against SEC",
        "summary": (
            "The D.C. Circuit granted Grayscale's petition and vacated the SEC "
            "order denying its bitcoin ETP proposal."
        ),
        "event_type": "judicial",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "source_urls": [
            "https://law.justia.com/cases/federal/appellate-courts/cadc/22-1142/"
            "22-1142-2023-08-29.html",
            "https://www.courtlistener.com/docket/66681951/grayscale-investments-llc-v-sec/",
        ],
        "notes": (
            "Impact score 4: the ruling directly weakened the SEC's denial rationale "
            "for spot bitcoin ETPs and materially changed approval odds."
        ),
        "assets": [
            {
                "symbol": "GBTC",
                "market": "US",
                "asset_name": "Grayscale Bitcoin Trust",
                "asset_class": "us_equity",
                "relationship": "litigation_driver",
            },
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "underlying",
            },
        ],
    },
    {
        "event_date": date(2024, 1, 10),
        "title": "U.S. spot bitcoin ETPs approved",
        "summary": (
            "The SEC approved listing and trading of multiple spot bitcoin "
            "exchange-traded product shares."
        ),
        "event_type": "etf",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 5,
        "source_urls": [
            "https://www.sec.gov/newsroom/speeches-statements/gensler-statement-spot-bitcoin-011023"
        ],
        "notes": (
            "Impact score 5: regulated spot ETP access changed the marginal buyer base, "
            "advisor access, custody stack and public-market crypto beta."
        ),
        "assets": [
            {
                "symbol": "IBIT",
                "market": "US",
                "asset_name": "iShares Bitcoin Trust ETF",
                "asset_class": "us_equity",
                "relationship": "spot_etf",
            },
            {
                "symbol": "GBTC",
                "market": "US",
                "asset_name": "Grayscale Bitcoin Trust",
                "asset_class": "us_equity",
                "relationship": "spot_etf",
            },
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "underlying",
            },
        ],
    },
    {
        "event_date": date(2024, 4, 20),
        "title": "Bitcoin fourth halving completes",
        "summary": "Bitcoin's block subsidy fell from 6.25 BTC to 3.125 BTC at block 840,000.",
        "event_type": "protocol",
        "region": "Global",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 3,
        "source_urls": [
            "https://www.coinwarz.com/bitcoin-halving",
            "https://www.theblock.co/trackers/bitcoin-halving",
        ],
        "notes": (
            "Impact score 3: supply issuance changed mechanically, but halvings are "
            "pre-scheduled and their market effect is usually mediated by liquidity and demand."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "underlying",
            },
            {
                "symbol": "MARA",
                "market": "US",
                "asset_name": "MARA Holdings",
                "asset_class": "us_equity",
                "relationship": "miner_margin_proxy",
            },
            {
                "symbol": "RIOT",
                "market": "US",
                "asset_name": "Riot Platforms",
                "asset_class": "us_equity",
                "relationship": "miner_margin_proxy",
            },
        ],
    },
    {
        "event_date": date(2024, 4, 30),
        "title": "Hong Kong lists Asia's first spot virtual asset ETFs",
        "summary": (
            "HKEX welcomed Asia's first spot virtual asset ETFs, including "
            "bitcoin and ether products."
        ),
        "event_type": "etf",
        "region": "HK",
        "asset_classes": ["crypto", "hk_equity"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "source_urls": ["https://www.hkex.com.hk/News/News-Release/2024/240430news?sc_lang=en"],
        "notes": (
            "Impact score 4: Hong Kong confirmed an investable listed-product channel "
            "for spot VA exposure in Asia, though product scale remained smaller than U.S. ETFs."
        ),
        "assets": [
            {
                "symbol": "0388",
                "market": "HK",
                "asset_name": "HKEX",
                "asset_class": "hk_equity",
                "relationship": "market_operator",
            },
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "spot_etf_underlying",
            },
            {
                "symbol": "ETH",
                "market": "CRYPTO",
                "asset_name": "Ether",
                "asset_class": "crypto",
                "relationship": "spot_etf_underlying",
            },
        ],
    },
    {
        "event_date": date(2024, 5, 23),
        "title": "SEC approves exchange rule changes for spot ether ETPs",
        "summary": (
            "The SEC approved exchange rule changes allowing spot ether ETP "
            "listings to proceed toward launch."
        ),
        "event_type": "etf",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "source_urls": ["https://www.sec.gov/files/rules/sro/nysearca/2024/34-100224.pdf"],
        "notes": (
            "Impact score 4: ETH gained a regulated ETP path, but the impact was lower "
            "than BTC spot approval because staking was excluded and final trading depended "
            "on registration effectiveness."
        ),
        "assets": [
            {
                "symbol": "ETH",
                "market": "CRYPTO",
                "asset_name": "Ether",
                "asset_class": "crypto",
                "relationship": "underlying",
            },
            {
                "symbol": "ETHA",
                "market": "US",
                "asset_name": "iShares Ethereum Trust ETF",
                "asset_class": "us_equity",
                "relationship": "spot_etf",
            },
        ],
    },
    {
        "event_date": date(2025, 1, 23),
        "title": "U.S. executive order pivots to digital-asset leadership",
        "summary": (
            "Executive Order 14178 set a policy of supporting responsible "
            "growth and use of digital assets."
        ),
        "event_type": "policy",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "source_urls": [
            "https://www.whitehouse.gov/presidential-actions/2025/01/"
            "strengthening-american-leadership-in-digital-financial-technology/"
        ],
        "notes": (
            "Impact score 4: the federal policy posture changed materially, but many "
            "market effects still required agency rulemaking and legislation."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "policy_beneficiary",
            },
            {
                "symbol": "COIN",
                "market": "US",
                "asset_name": "Coinbase",
                "asset_class": "us_equity",
                "relationship": "regulated_exchange_proxy",
            },
        ],
    },
    {
        "event_date": date(2025, 3, 6),
        "title": "U.S. Strategic Bitcoin Reserve established",
        "summary": (
            "The White House ordered creation of a Strategic Bitcoin Reserve "
            "and U.S. Digital Asset Stockpile."
        ),
        "event_type": "policy",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 5,
        "source_urls": [
            "https://www.whitehouse.gov/presidential-actions/2025/03/"
            "establishment-of-the-strategic-bitcoin-reserve-and-united-states-digital-asset-stockpile/"
        ],
        "notes": (
            "Impact score 5: sovereign balance-sheet treatment shifted from seized-asset "
            "disposal toward reserve framing, a strong narrative and policy state change."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "reserve_asset",
            },
            {
                "symbol": "MSTR",
                "market": "US",
                "asset_name": "MicroStrategy",
                "asset_class": "us_equity",
                "relationship": "bitcoin_treasury_proxy",
            },
        ],
    },
    {
        "event_date": date(2025, 7, 18),
        "title": "GENIUS Act signed into law",
        "summary": "The GENIUS Act created a U.S. federal framework for payment stablecoins.",
        "event_type": "legislation",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 5,
        "source_urls": [
            "https://www.whitehouse.gov/briefings-statements/2025/07/"
            "the-president-signed-into-law-s-1582/",
            "https://www.whitehouse.gov/fact-sheets/2025/07/"
            "fact-sheet-president-donald-j-trump-signs-genius-act-into-law/",
        ],
        "notes": (
            "Impact score 5: stablecoins moved from fragmented enforcement and state "
            "regimes toward a federal issuance framework, affecting issuers, banks, "
            "payment networks and Treasury-bill demand."
        ),
        "assets": [
            {
                "symbol": "USDC",
                "market": "CRYPTO",
                "asset_name": "USD Coin",
                "asset_class": "crypto",
                "relationship": "stablecoin_framework",
            },
            {
                "symbol": "USDT",
                "market": "CRYPTO",
                "asset_name": "Tether",
                "asset_class": "crypto",
                "relationship": "stablecoin_framework",
            },
            {
                "symbol": "COIN",
                "market": "US",
                "asset_name": "Coinbase",
                "asset_class": "us_equity",
                "relationship": "stablecoin_infrastructure_proxy",
            },
        ],
    },
    {
        "event_date": date(2025, 9, 2),
        "title": "SEC and CFTC staff clear path for certain spot crypto trading",
        "summary": (
            "SEC and CFTC staff said registered exchanges are not prohibited "
            "from facilitating certain spot crypto asset products."
        ),
        "event_type": "regulation",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "source_urls": [
            "https://www.cftc.gov/PressRoom/PressReleases/9112-25",
            "https://www.sec.gov/newsroom/speeches-statements/sec-cftc-project-crypto-090225",
        ],
        "notes": (
            "Impact score 4: this clarified venue optionality and interagency alignment, "
            "but it remained a staff statement rather than final comprehensive legislation."
        ),
        "assets": [
            {
                "symbol": "COIN",
                "market": "US",
                "asset_name": "Coinbase",
                "asset_class": "us_equity",
                "relationship": "registered_exchange_proxy",
            },
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "spot_product_asset",
            },
            {
                "symbol": "ETH",
                "market": "CRYPTO",
                "asset_name": "Ether",
                "asset_class": "crypto",
                "relationship": "spot_product_asset",
            },
        ],
    },
    {
        "event_date": date(2026, 3, 17),
        "title": "SEC and CFTC issue crypto asset taxonomy interpretation",
        "summary": (
            "The SEC issued an interpretation on crypto-asset transactions, "
            "with CFTC guidance aligned to the interpretation."
        ),
        "event_type": "regulation",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 5,
        "source_urls": [
            "https://www.sec.gov/rules-regulations/2026/03/s7-2026-09",
            "https://www.sec.gov/newsroom/press-releases/2026-30-sec-clarifies-application-federal-"
            "securities-laws-crypto-assets",
            "https://www.cftc.gov/PressRoom/PressReleases/9198-26",
        ],
        "notes": (
            "Impact score 5: token classification and SEC/CFTC coordination changed "
            "the default legal analysis for issuance, staking, mining, wrapping and "
            "digital-commodity treatment."
        ),
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "digital_commodity",
            },
            {
                "symbol": "ETH",
                "market": "CRYPTO",
                "asset_name": "Ether",
                "asset_class": "crypto",
                "relationship": "taxonomy_subject",
            },
            {
                "symbol": "COIN",
                "market": "US",
                "asset_name": "Coinbase",
                "asset_class": "us_equity",
                "relationship": "regulatory_clarity_proxy",
            },
        ],
    },
]

for seed in STRUCTURAL_MARKET_EVENT_SEEDS:
    seed.setdefault("confidence", "high")
    seed.setdefault("status", "confirmed")


def seed_structural_market_events(s: Session) -> int:
    """Insert curated structural market events if absent. Idempotent by date and title."""
    inserted = 0
    for item in STRUCTURAL_MARKET_EVENT_SEEDS:
        existing = s.scalars(
            select(MarketEvent).where(
                MarketEvent.event_date == item["event_date"],
                MarketEvent.title == item["title"],
            )
        ).first()
        if existing is not None:
            continue
        event = MarketEvent(
            event_date=item["event_date"],
            end_date=item.get("end_date"),
            title=item["title"],
            summary=item["summary"],
            event_type=item["event_type"],
            region=item["region"],
            asset_classes=item["asset_classes"],
            impact_direction=item["impact_direction"],
            regime_score=item["regime_score"],
            confidence=item.get("confidence", "high"),
            status=item.get("status", "confirmed"),
            source_urls=item["source_urls"],
            notes=item["notes"],
        )
        event.assets = [
            EventAsset(
                symbol=asset["symbol"],
                market=asset["market"],
                asset_name=asset.get("asset_name"),
                asset_class=asset.get("asset_class"),
                relationship=asset.get("relationship"),
                metrics=asset.get("metrics", {}),
            )
            for asset in item.get("assets", [])
        ]
        s.add(event)
        inserted += 1
    return inserted
