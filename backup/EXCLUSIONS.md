# Excluded files/directories

Real configuration and private data were excluded at the user’s explicit request. Original files remain on the source machine.

| Group | Top-level path | Files |
|---|---|---|
| conversation/demonstration transcripts excluded with private data | `docs` | 12 |
| environment/browser/cache: regenerate, may contain login state | `__pycache__` | 5 |
| environment/browser/cache: regenerate, may contain login state | `agent` | 11 |
| environment/browser/cache: regenerate, may contain login state | `ai` | 4 |
| environment/browser/cache: regenerate, may contain login state | `data` | 5 |
| environment/browser/cache: regenerate, may contain login state | `database` | 2 |
| environment/browser/cache: regenerate, may contain login state | `docs` | 7 |
| environment/browser/cache: regenerate, may contain login state | `monitoring` | 8 |
| environment/browser/cache: regenerate, may contain login state | `outputs` | 1656 |
| environment/browser/cache: regenerate, may contain login state | `recommendation` | 2 |
| environment/browser/cache: regenerate, may contain login state | `routes` | 5 |
| environment/browser/cache: regenerate, may contain login state | `screening` | 2 |
| environment/browser/cache: regenerate, may contain login state | `scripts` | 2 |
| environment/browser/cache: regenerate, may contain login state | `services` | 45 |
| environment/browser/cache: regenerate, may contain login state | `tests` | 82 |
| environment/browser/cache: regenerate, may contain login state | `venv` | 44746 |
| generated agent/vendor tooling; not application runtime | `.agents` | 1818 |
| private SQLite including conversations/portfolio; excluded per user choice | `data` | 1 |
| private SQLite including conversations/portfolio; excluded per user choice | `docs` | 139 |
| private SQLite including conversations/portfolio; excluded per user choice | `outputs` | 36 |
| real configuration excluded per user choice | `.env` | 1 |
| runtime conversation/server logs excluded with private data | `docs` | 34 |
| runtime conversation/server logs excluded with private data | `outputs` | 12 |
| transient process/OS artifact | `This PC - Shortcut.lnk` | 1 |
| transient process/OS artifact | `data` | 31 |
| transient process/OS artifact | `docs` | 8 |

## Private SQLite/configuration paths excluded

- `.env`
- `data/stock_analyze.db`
- `docs/verification/analysis-resume/after-live-f0f73532.sqlite`
- `docs/verification/analysis-resume/after-live-f0f73532.sqlite.analysis-worker.lock`
- `docs/verification/analysis-resume/baseline.sqlite`
- `docs/verification/analysis-resume/main-live-f9a50737.sqlite`
- `docs/verification/analysis-resume/main-live-f9a50737.sqlite.analysis-worker.lock`
- `docs/verification/exchange-eod/qa-live.sqlite`
- `docs/verification/exchange-eod/qa-live.sqlite.exchange-eod-work.lock`
- `docs/verification/exchange-eod/qa-runps1.sqlite`
- `docs/verification/exchange-eod/qa-runps1.sqlite.analysis-worker.lock`
- `docs/verification/exchange-eod/qa-runps1.sqlite.exchange-eod-leader.lock`
- `docs/verification/exchange-eod/qa-runps1.sqlite.exchange-eod-work.lock`
- `docs/verification/global-chat/ui-qa.sqlite`
- `docs/verification/global-chat/ui-qa.sqlite.chat-conversation-6943507b446a230e07e45f57f1f9088365e59c6b5f4241be9e367ec63176a56f.lock`
- `docs/verification/global-chat/ui-qa.sqlite.chat-conversation-94505f82adbb72531b38b5e7dcb656dc85633dbc377db68ad8ae8f80d3470fff.lock`
- `docs/verification/global-chat/ui-qa.sqlite.chat-conversation-bb170f6ab3603b1446f435ddf3d07572467a3a62b6e70c1fbd6abeeff298b9f1.lock`
- `docs/verification/monitor-five-day/qa.sqlite`
- `docs/verification/monitor-five-day/qa.sqlite.analysis-worker.lock`
- `docs/verification/multi-source-news/qa-model-unavailable.sqlite`
- `docs/verification/multi-source-news/qa.sqlite`
- `docs/verification/multi-source-news/qa.sqlite.news-scheduler.lock`
- `docs/verification/qwen-rss/qa-description.sqlite`
- `docs/verification/qwen-rss/qa-description.sqlite.article-1.lock`
- `docs/verification/qwen-rss/qa-description.sqlite.llm-generation.lock`
- `docs/verification/reference-unavailable/qa-cold.sqlite`
- `docs/verification/reference-unavailable/qa-cold.sqlite.analysis-worker.lock`
- `docs/verification/snapshot-history/qa-live-a8a4ab40.sqlite`
- `docs/verification/snapshot-history/qa-live-b01c15c3.sqlite`
- `docs/verification/system-audit/edge.sqlite`
- `docs/verification/system-audit/flows-final.sqlite`
- `docs/verification/system-audit/flows-final.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/flows-final3.sqlite`
- `docs/verification/system-audit/flows-final3.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/flows-final3.sqlite.article-3.lock`
- `docs/verification/system-audit/flows-final4.sqlite`
- `docs/verification/system-audit/flows-final4.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/flows-final4.sqlite.article-3.lock`
- `docs/verification/system-audit/flows.sqlite`
- `docs/verification/system-audit/flows.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/qa.sqlite`
- `docs/verification/system-audit/qa.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/qa.sqlite.article-11.lock`
- `docs/verification/system-audit/qa.sqlite.article-3.lock`
- `docs/verification/system-audit/qa.sqlite.chat-conversation-2ee1e6797938fe4d19e0ef03e83d33c50972247a894cea7e21e859eb53cab865.lock`
- `docs/verification/system-audit/qa.sqlite.chat-conversation-5ec5c87795196efa160159386a4babf6b88876d7fe8014577356379026520ab1.lock`
- `docs/verification/system-audit/qa.sqlite.chat-conversation-c0afdeeccaa6262b014374c641052c1e44c328d768909de5cf241b7a9a7bb1f0.lock`
- `docs/verification/system-audit/qa.sqlite.chat-conversation-d0f01b3a12465282028fbeebb01abbd5a677b33fe4db0af3da783bca18de1614.lock`
- `docs/verification/system-audit/qa.sqlite.chat-conversation-d3d853b586ab7d9c2ec7170a3c2cc59c36c5af1a43708bdabbf62b44150007c6.lock`
- `docs/verification/system-audit/qa.sqlite.chat-conversation-d8d80cd3667105e19b6f5dadbd7f0730d57eddbdce59bc8f112c4b2f1b0c124b.lock`
- `docs/verification/system-audit/qa.sqlite.chat-conversation-de351797d985ab4ab2528c95eb3cc2435940b490c57fb67391c645ca4f16831f.lock`
- `docs/verification/system-audit/qa.sqlite.chat-conversation-e95db33917299b749879eeca17cca2ebd8f75229381bf5948ceb030d46a86da7.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-0a1c923a97df45389b92c7f861c87a29.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-3894e839ad11454ba607411dd20d16eb.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-3c846683b32c46d199448e32ed386e5c.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-810f453db27f4dd2ad3e465ac187407f.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-9e873896ca884881a6646b8f09bbb5a1.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-a2603d3bc0ec4736867a21f251ed6040.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-a992e8c25e204763b5739e71a2e0f89d.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-acc74f44c8be47d680d8b8dc61d917d4.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-c69679aa9f12400ab9fbe61c1537d4ca.lock`
- `docs/verification/system-audit/qa.sqlite.chat-turn-cc5403ab6edf4cf081a967efd63ab7c7.lock`
- `docs/verification/system-audit/qa.sqlite.exchange-eod-leader.lock`
- `docs/verification/system-audit/qa.sqlite.llm-generation.lock`
- `docs/verification/system-audit/scheduler-delay-final.sqlite`
- `docs/verification/system-audit/scheduler-delay-final.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/scheduler-delay-final3.sqlite`
- `docs/verification/system-audit/scheduler-delay-final3.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/scheduler-delay-final4.sqlite`
- `docs/verification/system-audit/scheduler-delay-final4.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/scheduler-delay.sqlite`
- `docs/verification/system-audit/scheduler-delay.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/scheduler-final.sqlite`
- `docs/verification/system-audit/scheduler-final.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/scheduler-final3.sqlite`
- `docs/verification/system-audit/scheduler-final3.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/scheduler-final4.sqlite`
- `docs/verification/system-audit/scheduler-final4.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/scheduler.sqlite`
- `docs/verification/system-audit/scheduler.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/config-selection-20261206/qa-cache.sqlite`
- `docs/verification/system-audit/config-selection-20261206/qa-cache.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/config-selection-20261206/selected-default/qa.sqlite`
- `docs/verification/system-audit/config-selection-20261206/selected-default/qa.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/fixes-20261203/edge.sqlite`
- `docs/verification/system-audit/fixes-20261203/flows-final4.sqlite`
- `docs/verification/system-audit/fixes-20261203/flows-final4.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/fixes-20261203/flows-final4.sqlite.article-3.lock`
- `docs/verification/system-audit/fixes-20261203/flows-final5.sqlite`
- `docs/verification/system-audit/fixes-20261203/flows-final5.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/fixes-20261203/flows-final5.sqlite.article-3.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.article-11.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.article-3.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-conversation-03eb63da1a60f1f29652132b027b1f76f3f00dedf5e26e028326c22d5d32f9f6.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-conversation-543a57f5867672a67337f466e7a5a7c1eb60e13111d29d717f4f5eac17cb96d9.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-conversation-697da61b2a70e3a772a11f88c7dae6d2fe40818b54a4b33925db574cb56f6a05.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-conversation-a2cf9862704692cf975bcd988f424a3670afb0f4b93edff6691349dc937e8117.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-conversation-b25eebc1218748e38658728f4e8c19d28791fb6967f99ba96eab32fc6d4ad81d.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-conversation-bf6575df80deb0dab956ef7bcedc018b8dc38d12831c7c7f5c6797ca3827ebb0.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-conversation-c3a77afcdb6f7e8609fc0d4e18c1983e6289f071646b4e4ed3888ab24e3fb007.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-conversation-f34a1016f4b037a3133c820ac777ff4460af9737bbd46a5fa8085f6efb03567d.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-131672e4d0dc4957b35fea0b4bf13922.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-1af7ae7aad1b4d7abe487dcc16e08ae5.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-21114068f3bd47679629849de3544378.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-23ca274d617542d182b05cea52c94715.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-2a1e487ab57140399de50b5a26b59089.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-5bc35c7407e04d86b53d7e99625ff0b0.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-63a70efc6bbc4a399383d2ef7a8e1309.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-70beb0940f1a4eac93aa8d777162cad0.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-8710c7bb7eaf4fba876b46061c19c88f.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-8b7f4f98390540279b529f464afb9ca4.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-8bd45775598e416f8791b2f7340f384e.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.chat-turn-f08a4746cecb44de9a24f56af82702eb.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.exchange-eod-leader.lock`
- `docs/verification/system-audit/fixes-20261203/qa.sqlite.llm-generation.lock`
- `docs/verification/system-audit/fixes-20261203/scheduler-delay-final4.sqlite`
- `docs/verification/system-audit/fixes-20261203/scheduler-delay-final4.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/fixes-20261203/scheduler-delay-final5.sqlite`
- `docs/verification/system-audit/fixes-20261203/scheduler-delay-final5.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/fixes-20261203/scheduler-final4.sqlite`
- `docs/verification/system-audit/fixes-20261203/scheduler-final4.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/fixes-20261203/scheduler-final5.sqlite`
- `docs/verification/system-audit/fixes-20261203/scheduler-final5.sqlite.exchange-eod-work.lock`
- `docs/verification/system-audit/provided-train-20261206/qa.sqlite`
- `docs/verification/system-audit/provided-train-20261206/qa.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/repro-20261206/qa.sqlite`
- `docs/verification/system-audit/repro-20261206/qa.sqlite.analysis-worker.lock`
- `docs/verification/system-audit/rss-holdout-20261206/harvest.sqlite`
- `docs/verification/system-audit/sealed-20261206/qa.sqlite`
- `docs/verification/system-audit/sealed-20261206/qa.sqlite.analysis-worker.lock`
- `docs/verification/usability-refinement/qa-baseline.sqlite`
- `docs/verification/watch-analysis-ux-20261206/qa.sqlite`
- `docs/verification/watch-analysis-ux-20261206/qa.sqlite.analysis-worker.lock`
- `docs/verification/watch-analysis-ux-20261206/qa.sqlite.chat-conversation-1955bd330525f5212fa7e1159abbf0b70a3187c3442b714317b38a3b73de4b51.lock`
- `docs/verification/watch-analysis-ux-20261206/qa.sqlite.chat-conversation-2e7d14d6f5db714f3037596403f003257571226d64f7d9fda41aeb9e74124cf2.lock`
- `docs/verification/watch-analysis-ux-20261206/qa.sqlite.chat-conversation-2f413f07ee60511923f99607e9c1e6a89eb3075ab16d68bd0f230d5e540f5da8.lock`
- `docs/verification/watch-analysis-ux-20261206/qa.sqlite.chat-conversation-5995b0c2dfe95f843e0de1dd2427966b5ababadd9bd94dc347d7fa5731def56a.lock`
- `docs/verification/watch-analysis-ux-20261206/qa.sqlite.chat-conversation-86fcaf227045bdc910eab6bca49c8a0cc258ad6859d8ff3b80a36a6d5aea00b4.lock`
- `docs/verification/watch-analysis-ux-20261206/qa.sqlite.chat-conversation-957ab25d45cac826708c63980aa8091be8780288a296a5ffa4793e580708ae1f.lock`
- `outputs/ui-ux-review/_capture/chat-only.sqlite`
- `outputs/ui-ux-review/_capture/chat-only.sqlite.analysis-worker.lock`
- `outputs/ui-ux-review/_capture/chat-only.sqlite.chat-conversation-72481cac9a09127e77a4d671a07e49b7ccdfc9874544afa349e94ce7f4588898.lock`
- `outputs/ui-ux-review/_capture/chat-only.sqlite.chat-conversation-b34643a28aff47752f2f1cb59425d10a4d6e8cf52001c4bc4b45d498ed56e826.lock`
- `outputs/ui-ux-v4/_qa/chat-capture.sqlite`
- `outputs/ui-ux-v4/_qa/chat-capture.sqlite.analysis-worker.lock`
- `outputs/ui-ux-v4/_qa/chat-capture.sqlite.chat-conversation-78fa09d31d4111afaa905b556b43496f3fa37c9f5a651433647a7d14e8a70de5.lock`
- `outputs/ui-ux-v4/_qa/chat-capture.sqlite.chat-conversation-c6e441c1a398ef9565f638fc6b33cb87660994d03d9c7bbf745ee97bb669a20d.lock`
- `outputs/ui-ux-v4/_qa/frozen.sqlite`
- `outputs/ui-ux-v4/_qa/frozen.sqlite.analysis-worker.lock`
- `outputs/ui-ux-v4/_qa/frozen.sqlite.chat-conversation-30b86090445016f836d2a36fe106c7adb3f590a0bfe81f4a88646e734d087295.lock`
- `outputs/ui-ux-v4/_qa/frozen.sqlite.chat-conversation-4c1f1db3cd1f5be0cbea4db45f561e70c4500fe034b9bf9317bea21e38058681.lock`
- `outputs/ui-ux-v4/_qa/frozen.sqlite.chat-conversation-a3b0da84511b8fa14c5f01383aeba4eb00d360ae9927dbadbf2f2a282288efd1.lock`
- `outputs/ui-ux-v4/_qa/frozen.sqlite.chat-conversation-ae3eff548c1a1df3fa7fff09ff6ba93b913cb662001a2744a6d8c23f2be4bc5c.lock`
- `outputs/ui-ux-v4/_qa/frozen.sqlite.chat-conversation-bfebe9ee9bdaec29864af825429f5a762fe4544f4cf98196333049fb5a9dc522.lock`
- `outputs/ui-ux-v4/_qa/frozen.sqlite.chat-conversation-f04246ebc7724e46c4e8a871a8495f563024d3c31a845b7566ac5aff342f00aa.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.analysis-worker.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-21d5610c7f7da9225f7ddc921bf85e533eaf722129d66aed0945db684c73f9f1.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-2ec52aa0edbf61aa19523dbc4534a776b7d5370e4676897a73b6c94ed0c21499.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-2fcb4015105143974aa8bb0738519d8752482c7ba74c30aae9dd338a711594d9.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-4eda3521fb2c7ebcd494ad9a9e2de858d9a1cead7a4095bd51b627cd89ce36e4.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-98d67712969f6d7087b5461737c53365007b610e72f31babac8df4220c7567d1.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-a2dda0c33c93cfaf4be9740714aff3d862c959547424fdf51be0c1cb8a8b3672.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-c05e86ca0013cbe67cea44e232811675c79f451866398b44f39a15a3835dc840.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-c1c2aabd01056597a49a977ce7d06aff380e6c320e7fea19a3d88e251d9ef8df.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-c4796b426112bafd64373d869c926da556760d10e2c231f4abc8366d4290ce8b.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-dba6ffb75ad2d4e8ff58c803428b07ca41fc8a57fd84d874dfada2d9e501577e.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-e8ca300684ca8d7264a3c4bc39540e74b3f54caf48b171d1daa45a2f44d2a679.lock`
- `outputs/ui-ux-v5/_qa/frozen.sqlite.chat-conversation-e8d4ed8eecc2351b3f712e2601cfa09ddd9e3619d12f04fd0a13549b1ae2a941.lock`
- `outputs/ui-ux-v5/_qa/edge-profile/Default/declarative_performance_observer.db`
- `outputs/ui-ux-v5/_qa/edge-profile/Default/heavy_ad_intervention_opt_out.db`
- `outputs/ui-ux-v5/_qa/edge-profile/Default/load_statistics.db`
- `outputs/ui-ux-v5/_qa/edge-profile/Default/EdgeHubAppUsage/EdgeHubAppUsageSQLite.db`
- `outputs/ui-ux-v5/_qa/edge-profile/Default/Storage/ext/ihmafllikibpmigkcoadcmckbfhibefp/def/declarative_performance_observer.db`
- `outputs/ui-ux-v5/_qa/edge-profile/GPUPersistentCache/DawnGraphiteCache/IJJICRHIKXILGDQE2YZMDJ6ISY4OJJCG/cache.db`

## Additional structured private-state snapshots excluded

These test outputs carry holdings/portfolio rows; public screenshots remain as explicitly approved.

- `docs/verification/analysis-resume/production-data-after.json`
- `docs/verification/analysis-resume/production-data-before.json`
- `docs/verification/dashboard-unslop/responses.json`
- `docs/verification/exchange-eod/production-before.json`
- `docs/verification/exchange-eod/user-data-after.json`
- `docs/verification/global-chat/offline-real-results.json`
- `docs/verification/global-chat/qa-ui-results.json`
- `docs/verification/global-chat/ui-real-results.json`
- `docs/verification/snapshot-history/production-browser.json`
- `docs/verification/snapshot-history/production-final.json`
- `docs/verification/snapshot-history/production-preservation-before.json`
- `docs/verification/system-audit/manifest-before.json`
- `docs/verification/system-audit/manifest-final.json`
- `docs/verification/three-screen-design/responses.json`
- `docs/verification/system-audit/api/P01.json`
- `docs/verification/system-audit/api/ui-mutations.json`
- `docs/verification/system-audit/fixes-20261203/api/P01.json`
- `docs/verification/system-audit/fixes-20261203/api/ui-mutations.json`
- `docs/verification/system-audit/fixes-20261203/before/manifest-final.json`
- `docs/verification/system-audit/fixes-20261203/before/personal-rows.json`
- `outputs/ui-ux-review/_capture/db-before.json`
