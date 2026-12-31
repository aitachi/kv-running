# 历史实验文件与校验索引

收录仓库实验记录、代码、论文、图表与技术文档。按 Git 暂存区对象字节计算 SHA-256。以相同 Git 换行设置复核，避免把工作树的自动换行转换误判为数据漂移。文件数量不代表独立实验数。

[结论和成熟度](RESEARCH_LEDGER.md) · [项目入口](README.md)

|目录|文件数|
|---|---:|
|.github|1|
|01_evidence|140|
|02_selective|35|
|docs|43|
|examples|104|
|results/ablation|10|
|results/base|20|
|results/decision|14|
|results/dispatch|55|
|results/engine|12|
|results/frontier|4|
|results/guard|35|
|results/kernel|23|
|results/online|12|
|results/operator|17|
|results/placement|7|
|results/probe|6|
|results/probes|9|
|results/risk|17|
|results/rowtest|9|
|results/shape|14|
|results/slots|7|
|results/stability|3|
|results/state|14|
|results/turns|6|
|root|12|
|tests|25|
|tools|17|

## .github

|文件|字节|SHA-256|
|---|---:|---|
|[.github/workflows/cpu.yml](.github/workflows/cpu.yml)|741|`ef33840a62f13c25108d4c8f486d51e9d85adc80b7933882575be44ab0fd7d1f`|

## 01_evidence

|文件|字节|SHA-256|
|---|---:|---|
|[01_evidence/README.md](01_evidence/README.md)|28885|`a990b1329bab9c384a3c309067cc766c3866bfc63efbd279023eba21877d8449`|
|[01_evidence/evidence_zh.pdf](01_evidence/evidence_zh.pdf)|303439|`337841ccd2804e436fab009f2a75492b0c47d266b631924691a9530dee5221c9`|
|[01_evidence/figures/ablation.svg](01_evidence/figures/ablation.svg)|95394|`9211366aae3b43ded790af9cad944de069675db3fe91818f5499ad690b56b596`|
|[01_evidence/figures/controls.svg](01_evidence/figures/controls.svg)|91534|`a6eb5aa81c4ea54f88bdb4515dca76e8c25b4bc7534236c26b8ca5780915cb14`|
|[01_evidence/figures/costs.svg](01_evidence/figures/costs.svg)|99690|`36681c65fea5df4a36f4be1753a85e024b325de93b330180ac47bb1c9367eeae`|
|[01_evidence/figures/design.svg](01_evidence/figures/design.svg)|107258|`10c0f7497b34a4b8b61c2f8b78a239eab474b91da4c9577efc43f2b5b645ed87`|
|[01_evidence/figures/flips.svg](01_evidence/figures/flips.svg)|91894|`ae15f68201bcf664e0035ca64510bc5d4836d44750ba6300e60cf994d197254c`|
|[01_evidence/figures/references.svg](01_evidence/figures/references.svg)|78317|`60077e5ef22b33b5896360d04a564b7d3d0148a0e655d7880ce2e29d8e54cd2e`|
|[01_evidence/figures/revisit.svg](01_evidence/figures/revisit.svg)|106125|`a225107c945f62b8b73742d0799e3d2640962381abbae645f19d4eabace25c36`|
|[01_evidence/kernel/README.md](01_evidence/kernel/README.md)|37798|`080514973a110733137d8b0dbf8bb43cf816ee5ac87b5f0ca7d76c78e5779aba`|
|[01_evidence/kernel/article.pdf](01_evidence/kernel/article.pdf)|433029|`f82287c8e31433d679a290fdeb6619fd11a11ab31462c70046e91d7a5baed58c`|
|[01_evidence/kernel/article.tex](01_evidence/kernel/article.tex)|117785|`2d4af8a4da2e630b9bbb07e89b0602e0777455eeec2ac7e2af055ad9b65988e8`|
|[01_evidence/kernel/authors.tex](01_evidence/kernel/authors.tex)|118|`1193440e776ef8d103a07e970048ec230ab86fbb3732539a281f12893466b027`|
|[01_evidence/kernel/figure.pdf](01_evidence/kernel/figure.pdf)|20961|`e99956dce8a05b3bbe3d0dc8e010b664f1189d28a96d93508a4fc118ff9e14d0`|
|[01_evidence/kernel/figures/awq.svg](01_evidence/kernel/figures/awq.svg)|77869|`b258e2dd9acd16a5151956f23a66cd106b8a56a762f11f836702f2d54b2f0048`|
|[01_evidence/kernel/figures/bifresh.svg](01_evidence/kernel/figures/bifresh.svg)|65992|`2f835c82e10eee675e14fa9b4253dfd60f6f091475c2ca6769e009b66bbb6090`|
|[01_evidence/kernel/figures/bypass.svg](01_evidence/kernel/figures/bypass.svg)|97459|`14511671c8a1724b9bbd78fcae8405a7cac844035a5c4f21d64a2d5caafed0e4`|
|[01_evidence/kernel/figures/capacitygrid.svg](01_evidence/kernel/figures/capacitygrid.svg)|63508|`9108d94a566a4d2fcf4f442d392bbdbf08bea26c09eee7ba370a2c81731421b7`|
|[01_evidence/kernel/figures/cases.svg](01_evidence/kernel/figures/cases.svg)|84132|`ae300b24b3a117a44fb81f2d8b285291ec97d0ab9b7ec9bddfea2fa03a8b350e`|
|[01_evidence/kernel/figures/clientturn.svg](01_evidence/kernel/figures/clientturn.svg)|84725|`7444947cf25a456279257ca74bec334fd449d314a4f9bcfa62e42d07607efe00`|
|[01_evidence/kernel/figures/direction.svg](01_evidence/kernel/figures/direction.svg)|91498|`68e49a40f072866c51ba0ab3958d2477d32bc359ea64743aafdcec591a6450ec`|
|[01_evidence/kernel/figures/gapfloor.svg](01_evidence/kernel/figures/gapfloor.svg)|81700|`b8a786e78e3ecd0dbafce40b0cc18b7d6f1734760e4254b722fceab58f33ea6a`|
|[01_evidence/kernel/figures/heldout.svg](01_evidence/kernel/figures/heldout.svg)|79055|`b87e56f5a4813965f2ea639acd245039cc48ca12e8ee56fc298e7109fca05b08`|
|[01_evidence/kernel/figures/kv21.svg](01_evidence/kernel/figures/kv21.svg)|91664|`9c1b440e684487d4db07f51c466368314622e36c92d6557001e3609b00d0f77d`|
|[01_evidence/kernel/figures/lane.svg](01_evidence/kernel/figures/lane.svg)|77255|`0558b2a0478de0e7c253ab8ed4eff587fa877142498e441d8d331155fccaa25d`|
|[01_evidence/kernel/figures/ledger.svg](01_evidence/kernel/figures/ledger.svg)|120429|`b3e8cf81c378a18a649840459e1107d8354fbd7494f0d291b8075e3af3900192`|
|[01_evidence/kernel/figures/lengthturn.svg](01_evidence/kernel/figures/lengthturn.svg)|66244|`0b9d7c64934e3be4da5630ffa4046bc575c0a09469ab681a06139716449cff04`|
|[01_evidence/kernel/figures/matched.svg](01_evidence/kernel/figures/matched.svg)|79410|`f78b4101c9792d59e94a6b3f6c66f224343280ebe411c43d6dc51d5173a3d0f1`|
|[01_evidence/kernel/figures/memory.svg](01_evidence/kernel/figures/memory.svg)|69818|`113d510bbbfaf5f4e638c414b76090f73435e8a74fa56ed3839effc851d8d81e`|
|[01_evidence/kernel/figures/method.svg](01_evidence/kernel/figures/method.svg)|119913|`cc0a68867f2298e1721e6efd0c9a33df3dce694d7e7194cf1019f98867d1fd5b`|
|[01_evidence/kernel/figures/mix15.svg](01_evidence/kernel/figures/mix15.svg)|85191|`669d4d5baf7cdbfb960b3201ec556f1039d2b2471acfe16952f0f9ec3fc3f982`|
|[01_evidence/kernel/figures/mono20.svg](01_evidence/kernel/figures/mono20.svg)|75914|`baa71de81d91260eca38d420ec32aaa531567b8eda22db2d1d8096217f0cad8a`|
|[01_evidence/kernel/figures/od22.svg](01_evidence/kernel/figures/od22.svg)|83710|`c3e415b23955955f510d876d67f8c7615def053fdc9ac313e52714d2c66786f2`|
|[01_evidence/kernel/figures/op21.svg](01_evidence/kernel/figures/op21.svg)|98684|`197e745f37e51dadefe338dad540ce721ea889c2562f3731e174102aa6684701`|
|[01_evidence/kernel/figures/oracle19.svg](01_evidence/kernel/figures/oracle19.svg)|75696|`cb0bf7ddc67796b92b9a9524066e12c0fe4290801caf6755bec0c2f90b13b253`|
|[01_evidence/kernel/figures/overview.png](01_evidence/kernel/figures/overview.png)|126996|`746eb86b8c3d9170195a9a24499f217d0a96349d28d527111684263da0494ec8`|
|[01_evidence/kernel/figures/overview.svg](01_evidence/kernel/figures/overview.svg)|76571|`ba89e00475f5a0e527287bc5352cd59bf776eb0af760eb95d6336b680de1c804`|
|[01_evidence/kernel/figures/pairs21.svg](01_evidence/kernel/figures/pairs21.svg)|95430|`3e8a36f689e002830855052645bbe527b772079f4a109f0d6a62f6249a5ba185`|
|[01_evidence/kernel/figures/placement.svg](01_evidence/kernel/figures/placement.svg)|78866|`2e421be83e7df85a14905c770ba5a9208b9a7ccfe7662c505ae3ff636da36d5f`|
|[01_evidence/kernel/figures/positions.svg](01_evidence/kernel/figures/positions.svg)|87292|`607c81a9c1119e489d0e38ac0731b4f5ce2acd4a090f4dfa63057d6a5c3c3c44`|
|[01_evidence/kernel/figures/probehttp.svg](01_evidence/kernel/figures/probehttp.svg)|77856|`8a3b513fac9bd5c6768c2d6cdf6c3ab48ef6fb3d98b72b4b83cb63d1be7e2b3a`|
|[01_evidence/kernel/figures/projection19.svg](01_evidence/kernel/figures/projection19.svg)|84448|`6c792d657b252e9f4fdac423d6327aacbe1f591e029181fcccc02ee35cb94b94`|
|[01_evidence/kernel/figures/radius.svg](01_evidence/kernel/figures/radius.svg)|67383|`d84d7ba816624ff38755d6c6379e9d24872dc8adbb879a2e49ebe9dc6ebddc56`|
|[01_evidence/kernel/figures/rank.svg](01_evidence/kernel/figures/rank.svg)|65279|`498512138c3fc0906e0392743db7f37769b415dd4a785be6f8ee5aa1cb1c2632`|
|[01_evidence/kernel/figures/repeat.svg](01_evidence/kernel/figures/repeat.svg)|97253|`a593d43cdcc38913adf4c7b304475e17740e297fd39c5a38595b23abd0a39f2f`|
|[01_evidence/kernel/figures/rowlength.svg](01_evidence/kernel/figures/rowlength.svg)|68152|`102715c0311ce667220d36153b4ba27b0126be3a4588294b5d18d879a9c616df`|
|[01_evidence/kernel/figures/screen.svg](01_evidence/kernel/figures/screen.svg)|88838|`67e47169929dffd9f782e76257989ceae82a64d25293d92d8b28fa6e854de8f8`|
|[01_evidence/kernel/figures/service.svg](01_evidence/kernel/figures/service.svg)|73680|`f60e252dda770893b9581db4ea4390084b88aa86a4e1aa5c44bfb9952baf3473`|
|[01_evidence/kernel/figures/stop20.svg](01_evidence/kernel/figures/stop20.svg)|83546|`2664e76e0c303cb2ffa93814d39312c0d5adf697418f700e783d6c793a0a69ef`|
|[01_evidence/kernel/figures/stophold14.svg](01_evidence/kernel/figures/stophold14.svg)|92496|`a911a8c9aa993f4c34b16aa97f85f116c80f0f125a8ec79368b9105a914bd114`|
|[01_evidence/kernel/figures/stopnew.svg](01_evidence/kernel/figures/stopnew.svg)|93275|`3910f239f8f3297360bacace001fc56ac7aa4e1ca48b9599910cd05a7b1eb306`|
|[01_evidence/kernel/figures/stopold.svg](01_evidence/kernel/figures/stopold.svg)|91952|`da9c2fb3fd2c62449dcb20fb65105d257d6c0bd6be858ce135191d46ceed07d9`|
|[01_evidence/kernel/figures/swaps.svg](01_evidence/kernel/figures/swaps.svg)|91111|`98b64c1836ab1002f6f0547d0b0959e28a2712a250fc975fa10c1e9509bca845`|
|[01_evidence/kernel/figures/time.svg](01_evidence/kernel/figures/time.svg)|86429|`ad10e449bff1ca5dd9fb744f91058d6d3cb9a8c9aad0cb074dbf4762e1a9d2df`|
|[01_evidence/kernel/figures/trace.svg](01_evidence/kernel/figures/trace.svg)|86616|`920a672dfee94eae9832f4809956795502685fcfa520048da7dc642ea0c21dd6`|
|[01_evidence/kernel/figures/transfer.svg](01_evidence/kernel/figures/transfer.svg)|83938|`8e05afab5eb1b21f78d9b8f4caa21584249213ba2d0271084b77ef9f221ea4b5`|
|[01_evidence/kernel/figures/transfer15.svg](01_evidence/kernel/figures/transfer15.svg)|81621|`fcbee194616b5d924faa304f2d019668597a157a06a17579809023ae2c5a00de`|
|[01_evidence/kernel/figures/transfer18.svg](01_evidence/kernel/figures/transfer18.svg)|76742|`c44862695964513f17f04eb8cd6ef11db4635fdc87a814f4c146b6ce73ec0be1`|
|[01_evidence/kernel/figures/trial18.svg](01_evidence/kernel/figures/trial18.svg)|79324|`5a05a53bb278ee2f4c69debb7d0a3d03bf0a803e3e38bfc08abff467b4dff48c`|
|[01_evidence/kernel/figures/turns.svg](01_evidence/kernel/figures/turns.svg)|79753|`f4a433a666151a056053a44b79554363a3f8963018bfaa1b89b7d50f57412178`|
|[01_evidence/kernel/figures/wide.svg](01_evidence/kernel/figures/wide.svg)|72667|`4f8580f2a363119b4c48470e54cfccced27001be5b92784b36d5330c2bf7f56b`|
|[01_evidence/kernel/figures/writecross.svg](01_evidence/kernel/figures/writecross.svg)|78689|`1bb12b0e07ef5521a0ef753a211dd9ad4288a798cbc2f5fb0f1bccda0d83fea9`|
|[01_evidence/kernel/kernel_zh.pdf](01_evidence/kernel/kernel_zh.pdf)|618365|`74d01eb8ffb16cd8ac5028f8d97f77d89ab1f122f5139da93b61945974558944`|
|[01_evidence/kernel/measurements.md](01_evidence/kernel/measurements.md)|38350|`d46490eaddedeafff918e4b1cc898a4099eb27b4b48756522af4b150744436f7`|
|[01_evidence/kernel/theory.tex](01_evidence/kernel/theory.tex)|4197|`3c94fd646c05bb185e16245d3e9860706a56dbec9d4d493f78db7808419337d6`|
|[01_evidence/kernel/verdict.txt](01_evidence/kernel/verdict.txt)|165|`28fc5d5f64bedd58f7bd7268b52cc09c699717cc2751977645cfa5f2f2b31441`|
|[01_evidence/local/README.md](01_evidence/local/README.md)|7972|`633399c3746af4aa7fd1b928dae5bd52dba92eca19dabd46000b5e73896a0562`|
|[01_evidence/local/article.pdf](01_evidence/local/article.pdf)|294665|`48d74642ed1cc23c2b408a6151f21273b7ebaccff9b0c1d83cc7b075f5180701`|
|[01_evidence/local/article.tex](01_evidence/local/article.tex)|41199|`bdbba5291e0088a9311b8d9cc2c7b0a62beba58b103caeb34c038f35c05c31bb`|
|[01_evidence/local/authors.tex](01_evidence/local/authors.tex)|118|`1193440e776ef8d103a07e970048ec230ab86fbb3732539a281f12893466b027`|
|[01_evidence/local/figure.pdf](01_evidence/local/figure.pdf)|20961|`e99956dce8a05b3bbe3d0dc8e010b664f1189d28a96d93508a4fc118ff9e14d0`|
|[01_evidence/local/figures/cases.svg](01_evidence/local/figures/cases.svg)|111124|`bb186d71193d6524d2b7e19c7c970d10e104040e68c1de37916652eca8646bc0`|
|[01_evidence/local/figures/domains.svg](01_evidence/local/figures/domains.svg)|82049|`27c2cc23192a7cae8708023a827a62938057f6888563e52a0f183facb3554e5a`|
|[01_evidence/local/figures/flow.svg](01_evidence/local/figures/flow.svg)|137536|`bb570f785edd49fad77d49dd96adf84a843ab1e0e7b3572dc7edff08f6ed86da`|
|[01_evidence/local/figures/legacy.svg](01_evidence/local/figures/legacy.svg)|97171|`dc49503c2a51369141d78dba7a97b7f81489647b55ad0dc390bfbb2fc7c2a83d`|
|[01_evidence/local/figures/memory.svg](01_evidence/local/figures/memory.svg)|112765|`0cbddf7d9f4b1975ce1f928e44dfe080817ceaefd26828226fe0dbe8bc3e1a73`|
|[01_evidence/local/figures/overview.png](01_evidence/local/figures/overview.png)|130263|`08c0042b115d7c968b6b47e4f13fb143f88f80d003ca0b3a9587673dfaefa9a6`|
|[01_evidence/local/figures/overview.svg](01_evidence/local/figures/overview.svg)|79424|`6fa713e0d5c2668410545bf052eb68b237c62908c697e26c6db465dc3595c6fb`|
|[01_evidence/local/figures/radius.svg](01_evidence/local/figures/radius.svg)|80887|`216d3495282fbaf0d9575ca68f563b41fcc84266b0abf1cdbe134970e2158585`|
|[01_evidence/local/figures/replay.svg](01_evidence/local/figures/replay.svg)|93551|`82b3793557c775fded04a3888181165cd2a65353fe0fb232746aeb47c9c75cf8`|
|[01_evidence/local/figures/time.svg](01_evidence/local/figures/time.svg)|102578|`fa6bd5adbf9aadde5d8d9904a7096fb586894d07aedd2303d3698fff87f3d780`|
|[01_evidence/local/local_zh.pdf](01_evidence/local/local_zh.pdf)|354522|`b7e7c684baa60ab9d07b128dcda5ef5ebaf954b7d4063a8bf02bac181f6e8055`|
|[01_evidence/local/measurements.md](01_evidence/local/measurements.md)|5503|`6c5ea25fe5b39b885d5874950325a7664327d6e3c2f976f6d3a2e3375c8c5310`|
|[01_evidence/local/theory.tex](01_evidence/local/theory.tex)|4197|`3c94fd646c05bb185e16245d3e9860706a56dbec9d4d493f78db7808419337d6`|
|[01_evidence/local/verdict.txt](01_evidence/local/verdict.txt)|313|`edd3c8a6680d981c45e8a8c716f94c42559a9f313f710ed0fe50dd8927962f90`|
|[01_evidence/measurements.md](01_evidence/measurements.md)|1822|`40770490e6fef4a26e71d0923f2e9e436736056448baf6055e313c27dd48097d`|
|[01_evidence/online/README.md](01_evidence/online/README.md)|12568|`60ab81083fb0d84ba09023bd4d2eb7183cb774ba4791b46ddbd8c32e5e7a5d93`|
|[01_evidence/online/article.pdf](01_evidence/online/article.pdf)|276348|`57ca46e0b80c411f7234c935563af2f3c7992ae72db737fe1d9b7162837ef9c3`|
|[01_evidence/online/article.tex](01_evidence/online/article.tex)|31845|`548a4b113c59448c92ce0df1aae4f8bf6f83281a847793a8939ef2bcb0120aec`|
|[01_evidence/online/authors.tex](01_evidence/online/authors.tex)|118|`1193440e776ef8d103a07e970048ec230ab86fbb3732539a281f12893466b027`|
|[01_evidence/online/figure.pdf](01_evidence/online/figure.pdf)|20961|`e99956dce8a05b3bbe3d0dc8e010b664f1189d28a96d93508a4fc118ff9e14d0`|
|[01_evidence/online/figures/confirm.svg](01_evidence/online/figures/confirm.svg)|90002|`3b208dbee91e797d72445f786fb784ccea091764d62cffa773630cf4e1ed8c1d`|
|[01_evidence/online/figures/costs.svg](01_evidence/online/figures/costs.svg)|103904|`1621ddb45d03f25f2a87af65768a6dff8073200833942185a07a017940ddd66c`|
|[01_evidence/online/figures/online.svg](01_evidence/online/figures/online.svg)|78694|`12f1eb12fc0e891f1321981c392c68a593daa3ab5119e0c2479e6711039f232b`|
|[01_evidence/online/figures/rank.svg](01_evidence/online/figures/rank.svg)|88612|`5dee1e400bd86eaa468a0827234c1958acee8c2891489c6be08715aa93793aca`|
|[01_evidence/online/figures/risk.svg](01_evidence/online/figures/risk.svg)|88659|`c2c78946e047dc2919edfe8743fe7fa1ef4186b36729fbadee0636304571c1f1`|
|[01_evidence/online/measurements.md](01_evidence/online/measurements.md)|6871|`e30cb55ac9937c129b17f403c89f44cd22f1ec70ad58ed4bbeb48b424fa2b968`|
|[01_evidence/online/online_zh.pdf](01_evidence/online/online_zh.pdf)|274429|`76aa43941e0954a638fdedb2e75d244d0ba191ce0f773602feee3cec46df5a4d`|
|[01_evidence/online/theory.tex](01_evidence/online/theory.tex)|4197|`3c94fd646c05bb185e16245d3e9860706a56dbec9d4d493f78db7808419337d6`|
|[01_evidence/online/verdict.txt](01_evidence/online/verdict.txt)|236|`ef3d6010cc1cabf76cc1beccf1b2f86abbdcb3c38fafd8185a251277fd0a0be2`|
|[01_evidence/operator/README.md](01_evidence/operator/README.md)|9782|`98ddd13c72660cf03dac02f039d7944d0824762a929ff9a3bb58c214350a1f2d`|
|[01_evidence/operator/article.pdf](01_evidence/operator/article.pdf)|261158|`49a99ea3c449589c89fba32d18b255a637a6297b5bff5b10c28ddab3fc84c88a`|
|[01_evidence/operator/article.tex](01_evidence/operator/article.tex)|24428|`9430bf84cf1cf142ad47a5f7292ffefa65f43458e51471dd4c40f12ef5ae8183`|
|[01_evidence/operator/authors.tex](01_evidence/operator/authors.tex)|118|`1193440e776ef8d103a07e970048ec230ab86fbb3732539a281f12893466b027`|
|[01_evidence/operator/figure.pdf](01_evidence/operator/figure.pdf)|20961|`e99956dce8a05b3bbe3d0dc8e010b664f1189d28a96d93508a4fc118ff9e14d0`|
|[01_evidence/operator/figures/bound.svg](01_evidence/operator/figures/bound.svg)|118582|`7faa477bf41ad0aaa2a107be73fa1dcd86b18177122a023485ea6886d55158d3`|
|[01_evidence/operator/figures/cost.svg](01_evidence/operator/figures/cost.svg)|103996|`85b0855bd14fbd65bdb44dbad9cc89061cd72a02c1e3a9aea5ab7fca369f786c`|
|[01_evidence/operator/figures/overview_ops.svg](01_evidence/operator/figures/overview_ops.svg)|69399|`35b62d30f2e6e7cbdce63132b9f32b241b069af262c656b449f6838661b1356f`|
|[01_evidence/operator/figures/patch.svg](01_evidence/operator/figures/patch.svg)|77875|`40a6983c0d3f38617decd72fdec0f6f35c4c586d6a1bfc2d8a757be53d7b56e4`|
|[01_evidence/operator/figures/precision.svg](01_evidence/operator/figures/precision.svg)|100186|`ca8053888644d71cff0d804a57e04614301fe9a5463157504ec272708acd7daf`|
|[01_evidence/operator/figures/trace.svg](01_evidence/operator/figures/trace.svg)|102220|`a0510e817b1c988e38fe1b59bcbdfc90848ecfa4e7d2dde0edb4157ab4d8dee0`|
|[01_evidence/operator/figures/transfer.svg](01_evidence/operator/figures/transfer.svg)|95090|`092c2f997b9e41a21120f5354d12f86f9132651a792c57b7d633693fd6f25cb0`|
|[01_evidence/operator/measurements.md](01_evidence/operator/measurements.md)|14255|`bb5fa3e01269646ebba7184794c4c422f16ad697ef83e8d03ede4c4d13104f1d`|
|[01_evidence/operator/operator_zh.pdf](01_evidence/operator/operator_zh.pdf)|322709|`4e727ff86c9c2fde5ab8e0022a4d38445b33876ea16d2096ef85c2b4cb47a69a`|
|[01_evidence/operator/pilot/README.md](01_evidence/operator/pilot/README.md)|2941|`870faad5d50391631a3120b6ef858ca21899369029aab3d7780957289f8c96ab`|
|[01_evidence/operator/pilot/measurements.md](01_evidence/operator/pilot/measurements.md)|5214|`7313794baf77be349f16b893d22d79d17ca542d583757910b8633e7574c1d3cb`|
|[01_evidence/operator/pilot/method.md](01_evidence/operator/pilot/method.md)|7412|`72cbf74fdbcee30272e0b6115b8f53e43eb757dc978da94a7a4d5206dc118289`|
|[01_evidence/operator/reproduce.md](01_evidence/operator/reproduce.md)|6333|`6a7e0006fbc4284c64cf6f312e499118df915908fe70fd15f7f5d77adbad4d76`|
|[01_evidence/operator/theory.tex](01_evidence/operator/theory.tex)|4197|`3c94fd646c05bb185e16245d3e9860706a56dbec9d4d493f78db7808419337d6`|
|[01_evidence/operator/verdict.txt](01_evidence/operator/verdict.txt)|338|`69617646a7a41189fc345be9b02716b903ef8157914382183d529268954760ae`|
|[01_evidence/state/README.md](01_evidence/state/README.md)|9432|`bd95d0195e6bffac8ddb2c391a28bd9150fb556603a2dea3b09c58cd1a0bc53f`|
|[01_evidence/state/article.pdf](01_evidence/state/article.pdf)|314295|`de744cde3317e2e125a97efa0e6bf5ba836b588e9ffb4a64bcbf09003c9cdd2d`|
|[01_evidence/state/article.tex](01_evidence/state/article.tex)|51164|`87d19083b9460363b692e4c9a28868cf54d03f4fcfc811ceaee56f21029ac141`|
|[01_evidence/state/authors.tex](01_evidence/state/authors.tex)|118|`1193440e776ef8d103a07e970048ec230ab86fbb3732539a281f12893466b027`|
|[01_evidence/state/figure.pdf](01_evidence/state/figure.pdf)|20961|`e99956dce8a05b3bbe3d0dc8e010b664f1189d28a96d93508a4fc118ff9e14d0`|
|[01_evidence/state/figures/ablate.svg](01_evidence/state/figures/ablate.svg)|89100|`ec983cad70394c6599f7380e5feed7776900e56dcbdcb9eb188e786e73a4d607`|
|[01_evidence/state/figures/bounds.svg](01_evidence/state/figures/bounds.svg)|83971|`7455d281028ee7346419b0f91a7bc0b9325e5a498dcf5416b436aca31a5f64ca`|
|[01_evidence/state/figures/cases.svg](01_evidence/state/figures/cases.svg)|111402|`21b4b84a62e250689237a7fe4c9549758e14d0968e59c7efb83cf1d9031cf75f`|
|[01_evidence/state/figures/memory.svg](01_evidence/state/figures/memory.svg)|84928|`3208c76c3d13dd6b8fe0192024ae8e5de14a9261b4108cd927240ec6e3bf5326`|
|[01_evidence/state/figures/overview.png](01_evidence/state/figures/overview.png)|136601|`3be2d11811e70b6d85107cfdeb78a61ffd4718869c488ed92bf58caa54e14f5a`|
|[01_evidence/state/figures/overview.svg](01_evidence/state/figures/overview.svg)|72613|`cb914f25a15291d905c3ba64de8e68c81b23a7d61beb7eae69b8311982fdf275`|
|[01_evidence/state/figures/scheme.svg](01_evidence/state/figures/scheme.svg)|125832|`72d7aa914f2ba7cd9166c33737ca68465ae8dc293ee39dd86e500af547843a5f`|
|[01_evidence/state/figures/scope.svg](01_evidence/state/figures/scope.svg)|83963|`759dacb9d95e667d29e992f99d5a581163b111f32e9521f72d461137d3ab3865`|
|[01_evidence/state/figures/sharing.svg](01_evidence/state/figures/sharing.svg)|96677|`6fdcf7e4bae65595f97c4e0d010560c8a883d179df7bf6d7c5689d413361f22c`|
|[01_evidence/state/figures/speed.svg](01_evidence/state/figures/speed.svg)|106165|`059ff3700a8bd07acf40d695e8b279a9d72613a56b266d9f853a42500493cc0b`|
|[01_evidence/state/figures/verify.svg](01_evidence/state/figures/verify.svg)|96935|`c92af5c337baab837509504f9cb99ed1ae3b1ca1d76073888781fcd9656efb31`|
|[01_evidence/state/measurements.md](01_evidence/state/measurements.md)|7237|`c788a70d62cd47910e63fc6491cf5049759ce2bd4225ee3f162e4489c15585db`|
|[01_evidence/state/state_zh.pdf](01_evidence/state/state_zh.pdf)|379162|`400f9d37e614b911d5252de3a27155c9b587d8e501790d66c9b646a9f747ba95`|
|[01_evidence/state/theory.tex](01_evidence/state/theory.tex)|4197|`3c94fd646c05bb185e16245d3e9860706a56dbec9d4d493f78db7808419337d6`|
|[01_evidence/state/verdict.txt](01_evidence/state/verdict.txt)|413|`937aed9d42c42958a6f0144b2ca055cb6d211408170f786ec1e54fafe8d4e16b`|

## 02_selective

|文件|字节|SHA-256|
|---|---:|---|
|[02_selective/README.md](02_selective/README.md)|29831|`1798d01bc7de49b949c7641f46714e5575935cdb98304dd63b87785a41f9e026`|
|[02_selective/article.pdf](02_selective/article.pdf)|270604|`542ed467c50467b429f0fe32812e2206fd63b67ff08a6a915c03b28fa5067985`|
|[02_selective/article.tex](02_selective/article.tex)|23513|`c77845b61a5d2294676e3e658f8c09db7823daf1bfdb41866d9ee3e807ffd8c3`|
|[02_selective/authors.tex](02_selective/authors.tex)|118|`1193440e776ef8d103a07e970048ec230ab86fbb3732539a281f12893466b027`|
|[02_selective/figure.pdf](02_selective/figure.pdf)|20811|`9780a9aea2e922689935e7385db92ab88593c3a7344cfd8c0fed0beed3e01aaa`|
|[02_selective/figures/audit20.svg](02_selective/figures/audit20.svg)|83659|`48f3575761a04c14d51556bcd6590c3ca6c8c458131f6f42720d963ad4a71471`|
|[02_selective/figures/capacity.svg](02_selective/figures/capacity.svg)|86606|`3932ba7d611aa5a19683a103e6668e59cc17405f18c4db7908638aa144aeb899`|
|[02_selective/figures/confirmation.svg](02_selective/figures/confirmation.svg)|95142|`2dddabb28e9c9cad79ce9cdad48d080f7f8203e47e4698d3573562efaa95d63e`|
|[02_selective/figures/cross21.svg](02_selective/figures/cross21.svg)|73996|`26e1e2afae22eab5494016cdb44259a4f1ce90e992adb6be6014e15330d58bbf`|
|[02_selective/figures/earlyqa.svg](02_selective/figures/earlyqa.svg)|87537|`9dbed88d9889e5f4afde0caa66a4c1f358de896424e27698a673135d37815325`|
|[02_selective/figures/fitqa.svg](02_selective/figures/fitqa.svg)|88348|`f76b8e7a054a7b317e07b3baa1e1ca63e99de4c7824f946f36d2dc932ed68948`|
|[02_selective/figures/hold19.svg](02_selective/figures/hold19.svg)|82884|`3c4d86176402ea0e4fdb1fe139b34cf4ca3450e2bf81939ed27ef60eb66fe89e`|
|[02_selective/figures/http.svg](02_selective/figures/http.svg)|79654|`599a609d8e1f7860705a8aff4c463bf53d19e6e35f5458bb4262748aef1c84d8`|
|[02_selective/figures/lane19.svg](02_selective/figures/lane19.svg)|93455|`39281aba0eb715eb722fd03aef4b42cf2de321d6e7af7bd126187e779f19de3a`|
|[02_selective/figures/natural.svg](02_selective/figures/natural.svg)|99971|`7c17a0ffe4db6076e6fc5ff160ad2f52bb94540783f083a24da85a08238c01cb`|
|[02_selective/figures/online.svg](02_selective/figures/online.svg)|109784|`5456778fae6a3a2708701ff6b0ba91873cda314f50d07be1df88e22b25ef18ef`|
|[02_selective/figures/oracle.svg](02_selective/figures/oracle.svg)|82006|`9e4aeea3c25716bc267a683e689158efa25bcb7afa4e052491cda268f377893c`|
|[02_selective/figures/packing.svg](02_selective/figures/packing.svg)|90530|`ee6708e8e7af2c8f9377a3f848f2e496ebe0652a246af6638c8a3485762794f3`|
|[02_selective/figures/pool.svg](02_selective/figures/pool.svg)|102695|`b4c7e0991a5ad196d165e452c6b25df1146c2cc8e420cd1356c8a83d7e7afe64`|
|[02_selective/figures/post19.svg](02_selective/figures/post19.svg)|84742|`c950a3c792c98746e581ade4aaf0ef84b357a42687226ab52a0a354cfd6f8a4a`|
|[02_selective/figures/protect21.svg](02_selective/figures/protect21.svg)|91562|`83317369902ad988a7df5bf71ef5d43b09158e606b0f337184c4b21e99118d6c`|
|[02_selective/figures/queue18.svg](02_selective/figures/queue18.svg)|88728|`4b61e941d83541d2584bf9c2cbb79a6eb81c5f54aa115cd8a7a7d0c1a986cf0b`|
|[02_selective/figures/repack.svg](02_selective/figures/repack.svg)|71181|`56efb2c71ba976ad85c0088852c443e3a2317d45922b2eeaaf65dbbb072e9516`|
|[02_selective/figures/reserve18.svg](02_selective/figures/reserve18.svg)|68411|`dc6f72da370a15771662e8ba7d0e3fda21ea660ad8a8761102f92462f005d6da`|
|[02_selective/figures/retries.svg](02_selective/figures/retries.svg)|102712|`54d0bd2229be2f13b20d5b426f281448b57c1bb951170e72ec7cea57a1e3d9f5`|
|[02_selective/figures/rowtest.svg](02_selective/figures/rowtest.svg)|81203|`c5176665466c6065e331a0f4b363cf03e20f966f57c5ee6fb67d6624c7c9394f`|
|[02_selective/figures/samegpu18.svg](02_selective/figures/samegpu18.svg)|87992|`04bc7e0ef8e83e0c6ff6001d1bd0237db2527a347a1383ca225fa0fcc776a51a`|
|[02_selective/figures/scaling.svg](02_selective/figures/scaling.svg)|84100|`e9262237c6f8b8f6dc3b197e48bd76ea9ca8bb27ec0f6e80c6620837bc2aa1d4`|
|[02_selective/figures/serve22.svg](02_selective/figures/serve22.svg)|83099|`2774eb57763e0f6c27a62c99d58b6f32dcbec4decc68c42be13f9d8a15c088c6`|
|[02_selective/figures/sparse.svg](02_selective/figures/sparse.svg)|99089|`c4a749a8ef6f6547fc093588eec597199743e06d7ad734a27b694945ebde821b`|
|[02_selective/figures/waiting.svg](02_selective/figures/waiting.svg)|83478|`b9b1040d939b330a3da44175670f8c730afbc25811573b093313001958ee6dc4`|
|[02_selective/guard.tex](02_selective/guard.tex)|27770|`d58e9a43b55242fcb8581c2fba49ca884153d63502bc254b1ab092c43745fac9`|
|[02_selective/measurements.md](02_selective/measurements.md)|27425|`5d4fcc21ef511aed04ca1f07c8f40d6553e24c916495ca529cc825a9ae624d41`|
|[02_selective/observations.tex](02_selective/observations.tex)|2310|`8a5bdab5b0368c990a2217f4b01b39d5953e5df8098b2ce1722d48de512c13a6`|
|[02_selective/selective_zh.pdf](02_selective/selective_zh.pdf)|514403|`18add74e972d3121bce9047454eaee3019bdcf65ef1c029ded7b4bbaf593b535`|

## docs

|文件|字节|SHA-256|
|---|---:|---|
|[docs/cache_ablation.md](docs/cache_ablation.md)|11177|`70550af5259e5c2f02ffcbd9febeeb55fe3c80467876b89738d5cc2de159a501`|
|[docs/engine/audit_rows.svg](docs/engine/audit_rows.svg)|90326|`b98fc84f9c63642d86c12b37a0e73db911802f8de77c1d2fb19d9737ee0e2c35`|
|[docs/engine/batch.svg](docs/engine/batch.svg)|103670|`c5e95512c3814290631df9725ae7fae539213a4e85cc35455953e07ba5afdef3`|
|[docs/engine/comparison.svg](docs/engine/comparison.svg)|82121|`473fda7f49584b23089dfed566c9835a97efdd93f6c57027f29dff4e9672ca60`|
|[docs/engine/decision.svg](docs/engine/decision.svg)|95668|`c54249e71e8085e2afbc0722e5bfb88ac3b872928745273e2a42241a8e7fa3d1`|
|[docs/engine/mechanism.svg](docs/engine/mechanism.svg)|130793|`a0bb1b63ce3e1ee1839d672707bbc666a3250aae6fa7d6f297ca2e25a147a699`|
|[docs/engine/memory.svg](docs/engine/memory.svg)|95275|`c98c9eda23e49509449be0e02268d65c048a4fd4ae3d211d305bbf9517ad96f3`|
|[docs/engine/quick.svg](docs/engine/quick.svg)|84552|`d7ae07478264faeda9361c0396927b54f349d7cfa3d1530b8837a0819fc453fc`|
|[docs/engine/residency.svg](docs/engine/residency.svg)|90764|`e10456edd6d1527d9a1ca428b4ba913a81421ba2a4b14240fb4a9fa11a03d57d`|
|[docs/engine/retry_shape.svg](docs/engine/retry_shape.svg)|88115|`598b8155cdc6e640abdb0fbfac8083e08346730558bdbeff004fa53f406fd4a8`|
|[docs/engine/risk.svg](docs/engine/risk.svg)|93789|`2c859639a7843724e80087531c84c46829968b76e72baeeb9ae01932e23ecbf4`|
|[docs/engine_results.md](docs/engine_results.md)|19217|`c381703899d4bd3c45d3eb29829f0306de5de47a998246011f27818ff1ede2b9`|
|[docs/engine_study.md](docs/engine_study.md)|13965|`8eebce861f0340fbb0c91b829aa6f3e1ecbbbad9157ffb904476f82338d19279`|
|[docs/engine_study_zh.pdf](docs/engine_study_zh.pdf)|391506|`c9b8f24c4a0922a4b918bcefcfcd82fc48060c638caffbd995c19dc54e6a895f`|
|[docs/figures/README.md](docs/figures/README.md)|2322|`37a851f4687e1e2f505de9699031aa27580d3649b53e94831868fde791efa5ac`|
|[docs/figures/audit.svg](docs/figures/audit.svg)|122386|`75ca930399e8b01cec5cf39f83606d558c680f43f7656d4119b3b3d97993cb05`|
|[docs/figures/capacity.svg](docs/figures/capacity.svg)|70450|`76e2b9264549061a6bff809b7117f933e56baffd3fac91943bff9a00b40fce13`|
|[docs/figures/kernel.png](docs/figures/kernel.png)|167783|`712ac8ac0b92959a5e6aa6631fabdab758e7a3f60363777573a8bf9362aa9874`|
|[docs/figures/kernel.svg](docs/figures/kernel.svg)|107489|`55c0bb243bddc5353fee28497c0714bfecb3f60f16de0c6ef6ab0e2679becc0b`|
|[docs/figures/knowledge.svg](docs/figures/knowledge.svg)|134994|`ba723ae159372a3bbad13920435b22cb56a890d683de625c3ecd01b9de636aba`|
|[docs/figures/lengths.png](docs/figures/lengths.png)|167639|`32ffef4af11f7850f7fccc7df7eb3f495523ad88d3c8ed2014edf341bc081849`|
|[docs/figures/lengths.svg](docs/figures/lengths.svg)|82735|`4fcafc1ff97d3433d22a9c54619adf3b882d51fca0c08b48a0796cccf3e535a5`|
|[docs/figures/margin.svg](docs/figures/margin.svg)|115139|`66a1027108167b4d9a781c5ce126ac0d3fd849ae1e1101c4adef6763cbef7622`|
|[docs/figures/methods.svg](docs/figures/methods.svg)|139178|`d5eed7fc5fd934b3c066add8c274ea1f454924d3830aa689a007011ff0994f82`|
|[docs/figures/overview.png](docs/figures/overview.png)|177999|`540004f0582a42a575fc4b8e5ef626a5c916ffd0a338ca9a12c387aa9f917644`|
|[docs/figures/overview.svg](docs/figures/overview.svg)|76122|`23e51b4ea4b84b7e79eff15afe653e0c944fe5a52bb8cdd65d794ff1285a2a93`|
|[docs/figures/pairs.svg](docs/figures/pairs.svg)|87467|`9f0a5a0c0aadde149d6144a3d826023d991d3de126cbf0220cdb0c74d0f189a7`|
|[docs/figures/policy.svg](docs/figures/policy.svg)|138477|`66807bc29616a100e6c26a3426ed707b8d62d0b69adef183881ce150bc1538d7`|
|[docs/figures/precision.svg](docs/figures/precision.svg)|64630|`247b350ce16af0ddeb33d929892c00fa7ae8d8658ff611d82fab28dc9cb9e0b4`|
|[docs/figures/quant.svg](docs/figures/quant.svg)|95311|`56184bbebe5c8ef63b2cbe02a00acd986906fdf2077007b87f21f0191e43da4e`|
|[docs/figures/service.svg](docs/figures/service.svg)|113378|`4d3d63556c2dbd30ebe9811d04ec915b0821479d4e91b51b0f8c32f8e1e24bfd`|
|[docs/figures/workflow.svg](docs/figures/workflow.svg)|132295|`a96cf213853f1f1ac566e5363c78d77dd98c371a9334d300657b8c73b9ff7a54`|
|[docs/kv_audit_20261228.pdf](docs/kv_audit_20261228.pdf)|282673|`4e43d25797acef44cce8d44c3fccf81d2918d4b449b846d9f21f91df62fca637`|
|[docs/kv_research_report_zh.pdf](docs/kv_research_report_zh.pdf)|505484|`bcf0e8a5e3b86d8b0f55d8f69b6a223b2fbd6810ac093732dae166d6501a1b70`|
|[docs/operator_kv_cache_textbook.pdf](docs/operator_kv_cache_textbook.pdf)|1085960|`12da7dcb4128e027eb8ca942d1b5b682d3a16751d3798fda1dde72d73c21ef95`|
|[docs/stability/controls.svg](docs/stability/controls.svg)|98219|`ce08321008443379b275dfc54178e7683c8cf2f4d7930ad2703cf531b2ec33b1`|
|[docs/stability/events.svg](docs/stability/events.svg)|109202|`6619e6c741080289954a6d4d4696f14d265a40cfc725f3582da44b2487c4a00c`|
|[docs/stability/flow.svg](docs/stability/flow.svg)|135884|`b7e84bcb1bf2929b6d11c34af2bcaf3692aa3850982be214ec125df0a76631ac`|
|[docs/stability/latency.svg](docs/stability/latency.svg)|86990|`4bf11c7ca99bee40369501cf8394f1156bc2c8720a195a3e4753ec117d69720b`|
|[docs/stability/related.svg](docs/stability/related.svg)|129130|`61428cabfada1aa855bae3f373b7fbdd7f8656252276501bc41f60719c94a332`|
|[docs/stability_literature.md](docs/stability_literature.md)|7368|`77acbd0ecf1d676c70edf6460e6cff49f6fb536cd1c8c82b53fd6803ac6a4df1`|
|[docs/stability_study.md](docs/stability_study.md)|10822|`499a82fc53cb875fba38269ed0338d100d6359276caf3700d24040a329227dcb`|
|[docs/stability_study_zh.pdf](docs/stability_study_zh.pdf)|309298|`d012a8a0bac6076cd729b7e65b7d906ef0256511424e3cf941c5f8ed24aa7094`|

## examples

|文件|字节|SHA-256|
|---|---:|---|
|[examples/cache_analysis.py](examples/cache_analysis.py)|8531|`1b9fecdf6c6c6fe28e254bfb4127d04953e45fb99f005d9bded36bb425a3569c`|
|[examples/cache_probe.py](examples/cache_probe.py)|4825|`5bc659984bdac1a9f2df37b40b39b0be8a8c910c56d12dd32e608ce82989ef11`|
|[examples/cache_reference.py](examples/cache_reference.py)|2209|`d7cebf3e8fca492a71f4aa985d9ec837d437a07779d010301b5c4bbdedac6434`|
|[examples/cache_server.py](examples/cache_server.py)|2956|`b38360d05f3ae230c865d1b5ec83ef673566023fafdf9b2d46c34f10330a6192`|
|[examples/cuda_operator_lab.py](examples/cuda_operator_lab.py)|7174|`46205b17974c06b78340251d1dbd72da339ed29886ed551340049d61e29ce7f9`|
|[examples/decision.py](examples/decision.py)|9009|`546b3abf10e757231ab25deee01b62ce32f95a9f412dfb259a3c7edb9b70c3bd`|
|[examples/decision_audit.py](examples/decision_audit.py)|15611|`a77eff523fa6a5f3e0b73b6ab59d900c9c105d7cf4f343582f9ac0b5d606784f`|
|[examples/decision_inputs.py](examples/decision_inputs.py)|3526|`b7b3e2d456e61fe684e4f371ff08b99c0e4b251bc36e2c23987f261e510ea766`|
|[examples/decision_math.py](examples/decision_math.py)|958|`5715ee42183eef2d583e69b7b63e049ad776e25047b4a4aa32f4fcbc20db2378`|
|[examples/decision_oracle.py](examples/decision_oracle.py)|1617|`19009211862b283e80eb45b588243c642a31446bcac2b18e1b76616393e5b879`|
|[examples/embodied_router.py](examples/embodied_router.py)|2387|`a45659f75602f8f71c71cc4894b7ce26265ead7ef451304bfb1ee0041623f885`|
|[examples/engine_analysis.py](examples/engine_analysis.py)|12650|`e4c3c7de1dc8ba8109f00aeda8229d9bddedb90e36edd2fcaf92d105f8ce678e`|
|[examples/engine_batch.py](examples/engine_batch.py)|3307|`da21bcf584ae8ac15f399a9f390d30a985f798de483d6a2f76f88a637de7597c`|
|[examples/engine_live.py](examples/engine_live.py)|7084|`05649a16caf530f65bc68dfe6612d0a562a2e0f68c67f707d464c401ca04894f`|
|[examples/engine_margin.py](examples/engine_margin.py)|3442|`e9e0e631879884738226a43dc5abdd9af38d88a75cda73a44d13c2cdf73ec7d0`|
|[examples/engine_quality.py](examples/engine_quality.py)|2020|`3dba7e40a053c0e8aa71a31d74eea737e28890a4078ccadb9ece0d0a6c267599`|
|[examples/engine_residency.py](examples/engine_residency.py)|7268|`b33c51081c01e35f65d62c7d183467e1c8c67b7cebaa166ec913c34422e8b09b`|
|[examples/engine_retry.py](examples/engine_retry.py)|1470|`2ff49d8f041c46212e0386301534b145aca0596f84cd60878b68456e94d60fdb`|
|[examples/guard_ablation21.py](examples/guard_ablation21.py)|6522|`e466cf2aa20ef651eeeba23b880baa27ac6e68aa251edfefb17ea3613f7af9dd`|
|[examples/guard_audit.py](examples/guard_audit.py)|17580|`88d856760581d6f5865c8e275b52cfb1d72ae13b31e657e9a6f7b89faa1538af`|
|[examples/guard_bound.py](examples/guard_bound.py)|2906|`3f68ebdad295900f8b6cd0113327b33dacaddb5ee4d6d22ed8dbcb7ccef8c52e`|
|[examples/guard_cohort.py](examples/guard_cohort.py)|2922|`8ab06846e25ef8dc93383492b2f4fcd217a4180549aa4afcab3a836c2ea3a9a3`|
|[examples/guard_component.py](examples/guard_component.py)|2227|`85dde3773683af322f0fe5b2ec8a4560233f29ef58f91caf4408ad6520657cb5`|
|[examples/guard_diag.py](examples/guard_diag.py)|7261|`4a51477b60c4a94200b456a1d884b361ee83b27ca8d77cfdc8fc4180dac4f8ea`|
|[examples/guard_direction.py](examples/guard_direction.py)|10682|`5049a35a67af01eb76ee2e8366a38b552fcd21a2558765c8a1b82d6d211a504f`|
|[examples/guard_dispatch.py](examples/guard_dispatch.py)|24883|`0a9bdd71b908a0be0c215b14d5f5e0d8d43baf295ee2a420d71c1c8339e86bd9`|
|[examples/guard_followup.py](examples/guard_followup.py)|5915|`59391eca869c5ff310facbc1f6a889adab6493e3c9ee55751a3554d3657647bf`|
|[examples/guard_frontier.py](examples/guard_frontier.py)|6922|`fc2c47bb8bd4168aaf8df169e11230eb769850fa8ec75f07080e4d1964e34e76`|
|[examples/guard_head14.py](examples/guard_head14.py)|2409|`e3b94b4a45934827bf5bbfd504e16571d200877f552c8f146aba8bc5b38f92c8`|
|[examples/guard_history.py](examples/guard_history.py)|3230|`c05909159348884684eede431c3f603e1b3455f09a2e35a13f0890da7da0a88d`|
|[examples/guard_inputs.py](examples/guard_inputs.py)|3965|`4a75d9c33a7c538687c8029672e5b1cc83ab3a672d9623b7dc3116aba43a9f74`|
|[examples/guard_match.py](examples/guard_match.py)|2823|`28d0ac103671cadec6db5fe3fddf9ba076d2c061b1ee0365553af4877645b593`|
|[examples/guard_oracle.py](examples/guard_oracle.py)|2020|`87d68d7ba999ae866e90c4ee983c1a6880b60a05e42f4d42061bbdb88cf7b325`|
|[examples/guard_qa.py](examples/guard_qa.py)|3473|`5d28c065218731cf341349f08aec66a2fe023a02ad7784c72a99b37c9064d33b`|
|[examples/guard_quality.py](examples/guard_quality.py)|1794|`93cfc0c5504896336f74c6425f4a7e4b2f1c4f27b1a4de28ef7eb62d7045d57d`|
|[examples/guard_queue.py](examples/guard_queue.py)|7695|`e3bb383ca19884c28e9a7ff940f5159e788752aba7cb57f9b129803c116b2d55`|
|[examples/guard_rowaudit.py](examples/guard_rowaudit.py)|8680|`d3ac75b4810542c50f98a8383f4b2ba4ff049c43b671a91e38d0cba9ec8838bd`|
|[examples/guard_rows.py](examples/guard_rows.py)|2631|`d4e0c270f559787c5229c984d6267f4c0cc6c17015f1a4d9669f45ef90c07307`|
|[examples/guard_run.py](examples/guard_run.py)|3654|`ebc0b51b0b73afff4c67d04a909241a07e756c6c1171dbb5b9d6d06dab5c10b3`|
|[examples/guard_scale.py](examples/guard_scale.py)|7533|`b407cc68267d2d07d788b2f6178f552cb0f35275401182e59cd74b64689306f3`|
|[examples/guard_stop.py](examples/guard_stop.py)|1835|`8280d4222cd045cde3ea4fc6c2a62cacc07c4d5f669dc99cc5e090268f858586`|
|[examples/guard_transfer22.py](examples/guard_transfer22.py)|3817|`fef32d0160d14887c2ee46120b019412db1e83668deb3392f49edc259e7d9c55`|
|[examples/guard_width.py](examples/guard_width.py)|2149|`46eef49473a488e50744dd0d5236d95df517f0d6fa7de419833928ebe1edbb77`|
|[examples/kv_adaptive.py](examples/kv_adaptive.py)|7228|`3a2e1299888a02e51c16c7f71443b5bfca5ec50a08c9c88d381448fa5559ccd2`|
|[examples/kv_attention.py](examples/kv_attention.py)|6553|`ffedcef821f988dec8cbb4df36e862d3e4a3e3653e7bf773add15b9f5eb28b0a`|
|[examples/kv_audit.py](examples/kv_audit.py)|9065|`fbb777b0b5c4e41824c118e5bf944e67d53d9139e918503f0a6bdc839ef28e1d`|
|[examples/kv_boundary.py](examples/kv_boundary.py)|4400|`d2e8fd223d3be259b5e9b3061e78d150ea9fc01e8046178434392c09cca4636c`|
|[examples/kv_cache_lab.py](examples/kv_cache_lab.py)|4201|`124e80ae0f56981527d6b2ba34dbaede990086fcde6198940a9bbcaa540add99`|
|[examples/kv_diagnosis.py](examples/kv_diagnosis.py)|8531|`1af27d52ecd28b0063766d4686a1748adfb0b8ce6544de97eb7503fa8da25d2e`|
|[examples/kv_int8_lab.py](examples/kv_int8_lab.py)|5473|`fd997843e8d70a5f540d5333db8fe43bc306522a4855777a4501cffba1cc371d`|
|[examples/kv_operator.py](examples/kv_operator.py)|8201|`13eb2d1a3cfe47f80426b1cbd3ad17bcc5b6039544ab74340b1dd73a56411602`|
|[examples/kv_precision.py](examples/kv_precision.py)|4114|`fd9318260d92f7ca1a391ccbb3ba139f61fb962f388d7ea3e2292a92e6b08923`|
|[examples/kv_probe.py](examples/kv_probe.py)|9195|`13042bd83b7fade90b8705ff62b026706856c216a0805c57be96872dd9543a03`|
|[examples/kv_sweep.py](examples/kv_sweep.py)|4207|`5353dc5721a63652b0395699794fd498707a9003b81935dbed0ccb77832fb6ea`|
|[examples/lt_audit.py](examples/lt_audit.py)|14533|`3f16a1db1f4eed29859fdd85587cb3fa759bee2f4b8df336f837c424268df5fe`|
|[examples/lt_awq.py](examples/lt_awq.py)|20014|`1e1610b8fec469f11684c4d3dd871f13649ff670175dfbe5d4f95fcc58f3cf6b`|
|[examples/lt_inputs.py](examples/lt_inputs.py)|1932|`8501b6d61d4bfce7645adad20e4f52e8f4257f7cf1887a7bc3bf94bba4ffd7e4`|
|[examples/lt_rows.py](examples/lt_rows.py)|6456|`84cfea973f4b9f0d661fb2dbb86e54969b201ef2095e37a2f04bbcab3131bb25`|
|[examples/lt_run.py](examples/lt_run.py)|8771|`3b41a8382e33e3f9fa62c91e8540ba8985212588edc79e0bc0412a0ed5e3408c`|
|[examples/lt_trace.py](examples/lt_trace.py)|4834|`02cac942272e137a2a2571380b6cfa561247db1774d7fc3b9f24d2a90b5c8fb9`|
|[examples/lt_trial.py](examples/lt_trial.py)|4620|`d949476210ff03a37ce7e90f89e5525aecc96b14fade89d7abfef7cd7489812a`|
|[examples/online_audit.py](examples/online_audit.py)|10122|`b2af66d6e1f2e24dea03e29b4567b876fb9843f18ca545476840b97b0e3e26c5`|
|[examples/online_gate.py](examples/online_gate.py)|7510|`3b6ff79aad11aea35e9279320634443819106c7bf3e6cf1b48343cb27b61d7e2`|
|[examples/online_inputs.py](examples/online_inputs.py)|2393|`60462d447a1549c418e2bd40df7d509b25d5cbe795873173f398ee8195982510`|
|[examples/prefix_policy_lab.py](examples/prefix_policy_lab.py)|4386|`b8ef8a71ab91d83f9a29a186110a7228ba5814523169ed397fde3ae8102349f4`|
|[examples/probe_audit.py](examples/probe_audit.py)|12032|`5dda52562bae7654595102114ec8db020995bab83946259a13aa0e33a0461fb8`|
|[examples/probe_run.py](examples/probe_run.py)|8171|`41919fcb51a57ff84815652ff0879b35512925f86a6b0f3e0f592f53e4d49683`|
|[examples/risk_analysis.py](examples/risk_analysis.py)|12159|`8268d60fde3c5a93e7aed72c66c814cca542a1882d86556ee30ea044e666a49e`|
|[examples/risk_data.py](examples/risk_data.py)|2018|`6af5f259d3fe0294078def0257b46d87586d7952c933ebcec7697f6b734f5e75`|
|[examples/risk_gate.py](examples/risk_gate.py)|2295|`118da3e6bea28a6cec1c7eeeb29d35189596c1b038724daa07f93f4392050cd0`|
|[examples/risk_live.py](examples/risk_live.py)|14390|`0cb10ec4c4e53df79d1bb78339d71634c4997594b8369bb49121d31c1e9f632f`|
|[examples/risk_revisit.py](examples/risk_revisit.py)|6543|`3203853e2e703d11ee2e378347ccc12770e9980cacff55dbdbef0590935de44e`|
|[examples/row_audit.py](examples/row_audit.py)|4758|`74ffd9d3d6b9c95a482a227da12ccbbd4a1d0254bc6ac7554814af8b5807a603`|
|[examples/row_pack.py](examples/row_pack.py)|6131|`206c5215a4fa58e69f8be931e344852582d67ee65020e3e88a1fe07cf2a5043e`|
|[examples/row_reduce.py](examples/row_reduce.py)|4537|`a1e351ff0751e24f54d92be73ef0ca98737c61e491719c90e00f5719e90fcd7b`|
|[examples/sglang_prefix_demo.py](examples/sglang_prefix_demo.py)|1869|`39652faf74cf2d6a4adbba3b37ce03ed050eb157a61ca5c9ec0fdc10af6fbff8`|
|[examples/shape_analysis.py](examples/shape_analysis.py)|18756|`1ace423681b1c21163cdd02dc4853b23e5cc8b235ba941a7cf7f4aad21e5d42d`|
|[examples/shape_inputs.py](examples/shape_inputs.py)|1346|`5b1b87fa44d9cf6dcab44438f3a6b10de02bc64be42979253fb600a4e6ba2101`|
|[examples/shape_large.py](examples/shape_large.py)|5772|`e027315719cf3a3c0d4c8a4c5329dd2fad501e2cfa719d7de76e322227e202d7`|
|[examples/shape_natural.py](examples/shape_natural.py)|6327|`bf85764f68ea77cc5278036f5c17822128bfa20221cb66c1962b8c8bdb92b710`|
|[examples/shape_packed.py](examples/shape_packed.py)|3038|`e37e4d24985566dd65e329a5246e9f5e2199fae79d769b2d6597c4f69dfb92a9`|
|[examples/shape_plan.py](examples/shape_plan.py)|1839|`a7414c4e46c258f55e6aa00afec82e572a316b0718033d992bae9ab87bee2778`|
|[examples/shape_queue.py](examples/shape_queue.py)|2328|`98bb8eedd017e1b0d1a7f56ca44bfdda616a3c5764623faa1cb74d0171989543`|
|[examples/shape_ready.py](examples/shape_ready.py)|2690|`375dd480bfd5f1e3699f1de01cd4938bf6dd75f0110282bfc4eb97954a24285e`|
|[examples/shape_replay.py](examples/shape_replay.py)|2569|`ae0b5021274f3c3e6c076c315a05089d564922a5bad173a43cdee94a86a1229a`|
|[examples/shape_slim.py](examples/shape_slim.py)|3780|`2c75cbfcf8f44896ceba9b916bf725df1d5884b924ecf620d5c1682dd1633907`|
|[examples/shape_sweep.py](examples/shape_sweep.py)|2546|`7b824115166fc401599a5299c9b865467d0f8abbb8947384249af1638e4800b9`|
|[examples/slot_audit.py](examples/slot_audit.py)|5710|`ff52d6287cb98ee591be4d9e0af872750723353081f6c06b7a48dcf9e204a02d`|
|[examples/slot_capacity.py](examples/slot_capacity.py)|2288|`4707fc019eaf58e6a30ebe2726a008c8908cb83c0c6e85c5dc311e95301a749d`|
|[examples/slot_clients.py](examples/slot_clients.py)|2147|`a6a770adb4cac64b110997885371859de238454a7d9e30f1c9f7c080bc1291ec`|
|[examples/slot_inputs.py](examples/slot_inputs.py)|2690|`91d56d5578fb993d14ffe8a91f702a37e851a7d2d6108f21ba8830c6421899e6`|
|[examples/slot_sweep.py](examples/slot_sweep.py)|2623|`3aa82c7ea22fcc01c41ed5353414f9e507237451b910c64d7c7bc058017c67f9`|
|[examples/stability_analysis.py](examples/stability_analysis.py)|10981|`abcf874a98d1e00204d7902b50bb9023d8e18b371b99ebb50f364d5dbef520c2`|
|[examples/stability_data.py](examples/stability_data.py)|3295|`5181123ea6d623284730004ee8dec5efff258968112f0890688f79aafb0ade68`|
|[examples/stability_live.py](examples/stability_live.py)|5538|`815d96d55174fdd4c0d6d0cae053c4d84c5e82097f6b178883767c2e7c74b82e`|
|[examples/stability_policy.py](examples/stability_policy.py)|3143|`7914a2b58b58eb65d0687fea054dae441ecfed30dbac9f3359668317d03c2c71`|
|[examples/state_audit.py](examples/state_audit.py)|11928|`c5236b5ff870cd1a7dcb4ef577f12b1fee9eaf0bcd24d0c68a5ed7e805c77c77`|
|[examples/state_bound.py](examples/state_bound.py)|2057|`5e6c982c07d3fad131fce190e4f078cafa4fea91ff7a2cd097d925df7b0f08fe`|
|[examples/state_inputs.py](examples/state_inputs.py)|3727|`9c56642c22a0251e19c2b897914e80bd105420fc38007bb2246c344ba38d7a9d`|
|[examples/state_run.py](examples/state_run.py)|14288|`aa6f6e09dce7b0dbc2c78c88de6b66e3f6a1bdc231f970305406aa61b7b89302`|
|[examples/turn_audit.py](examples/turn_audit.py)|7193|`6f5aa8021f0a88ccd7c70acfbac087cdd11e4356a34ce1c12306f302431d1588`|
|[examples/turn_inputs.py](examples/turn_inputs.py)|2608|`818923b7193c329f442655b32c2cb327963d30778dfddaea039c734022e4f213`|
|[examples/turn_run.py](examples/turn_run.py)|3445|`a0e704f43a52913b6042559963620ad2bf37192fcca15f78730e87b84ed65a9d`|
|[examples/vllm_service_lab.py](examples/vllm_service_lab.py)|9550|`d733845854e44a176015096803453bde13e4c6ebdafdd3f7d9cc0ea04602c8cb`|

## results/ablation

|文件|字节|SHA-256|
|---|---:|---|
|[results/ablation/chunked.json](results/ablation/chunked.json)|70542|`db771d91bcde4f4cc28c61b826d13a2039d99737e1b2ce460e77dc887792b7ec`|
|[results/ablation/invariant.json](results/ablation/invariant.json)|70550|`a95256d979187eb5f4907fdbd3a8d291861d289cac943e5fa6e76bc47d344248`|
|[results/ablation/invariant_off.json](results/ablation/invariant_off.json)|70318|`0b4e0b31af70b1a09bd9bebce82280d0b5332ec4e2ab4715ff29604436557aa3`|
|[results/ablation/large.json](results/ablation/large.json)|70740|`ecd9dc6c458dc7907c9e34f53ec788bd98b6df5b5a3f899f8c1d37e8e2c9c341`|
|[results/ablation/lengths.json](results/ablation/lengths.json)|15691|`343b75def903a553e61c6cc51333ea1e0be34a6264af59ec70694cae020512c8`|
|[results/ablation/lifecycle.json](results/ablation/lifecycle.json)|866|`3e2a06ba0fad7a37628ca6adde1ae6d00cc925ca9d10bcba9b7fa4056786f8a8`|
|[results/ablation/off.json](results/ablation/off.json)|70084|`ac7cfeab9d7ed14613ba8b12c5f83a4aeed226aa982f3b8643573778018297ec`|
|[results/ablation/reference.json](results/ablation/reference.json)|12822|`74bdbce97ecc992444fb950ab9cfd6d2cabbd8fcb19d528f0cc3613940124b83`|
|[results/ablation/small.json](results/ablation/small.json)|70493|`aa56d50259494341950c9a52360647bb0273872bfea177fc922fadb72a317861`|
|[results/ablation/summary.json](results/ablation/summary.json)|39430|`668b9ca6ece47de49e39cf3168fda781ad5f2ed0d47f6a9ed0dbaf850b800650`|

## results/base

|文件|字节|SHA-256|
|---|---:|---|
|[results/audit_summary.json](results/audit_summary.json)|775|`5d96ea0d09c6c048e2b8a7a8f386787f7a7f7c6dc386b5b3d2cdbf59e3a34880`|
|[results/experiment_summary.json](results/experiment_summary.json)|1599|`b4ea4d1798949e9c77cc3782b14b7c768c02ded3445100f511aa4b253a179691`|
|[results/kv_cache_results.json](results/kv_cache_results.json)|1013|`68dbd99467d0d8cc5396dfc8a9be5ee8238d883abdf72c85102abb27cd82b2e2`|
|[results/kv_int8.json](results/kv_int8.json)|9861|`dd32bc494dad6b24cf4f0324b503cf20ac71707449e84be983614a033eec7ceb`|
|[results/llama_bench.log](results/llama_bench.log)|522|`321b94be8d2e4002e2f8cd66212c3f29fc813aaebab91b1f6feaec9b8f9e4974`|
|[results/llama_completion.log](results/llama_completion.log)|3293|`38e9164cf4affffe52a30e33f539cc30b6b94a568314c92adee98a303d66971b`|
|[results/llama_ctest.log](results/llama_ctest.log)|421|`f6b1ec04e0adbafba121ff8add40a585ee99b9d51ab9c5c014d3a66ce23f3d14`|
|[results/operator_audit.json](results/operator_audit.json)|618|`9087e4e865c425d4db7c763e53f4e2f17c8c9b15800baa77ea18ae4af785ec3b`|
|[results/operator_results.json](results/operator_results.json)|606|`664aaa4bf05b2c38d902bcd8ec36fbc6003e897cafe68df5713d5d10d7de3084`|
|[results/ordering_12.json](results/ordering_12.json)|30294|`2f7dc3e6e994e190c0bd92c3e21edc615f9f2fe7dd87f8f7cb81c3a686e36729`|
|[results/ordering_8.json](results/ordering_8.json)|20633|`9e416eadee95354e8eba781201d620f153b5909a5430511962895156440b00e9`|
|[results/prefix_policy.json](results/prefix_policy.json)|42422|`07da8d29ad3e0c5d4bd3b7bd29e63bdb04bd361234042bac103fd89f4fe4d9a9`|
|[results/sglang_demo.json](results/sglang_demo.json)|109|`7946ed72858fd17d8a285920edd054869f270b7a1f7257c2d9812aa8ef78651b`|
|[results/sglang_test.log](results/sglang_test.log)|148|`3b26fb605fab24331b165d5b72595cc31a44cf978768462aae562496a889469a`|
|[results/vllm_metrics.txt](results/vllm_metrics.txt)|77453|`0a647305e5bafb06cfb1deceed133b400f67b515d9e4d022f8fce4ef413e2f67`|
|[results/vllm_service.log](results/vllm_service.log)|0|`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`|
|[results/vllm_service_results.json](results/vllm_service_results.json)|1076|`c55442f2827d61e029488e5fa77d2213c211e83cd3ac19559e11bf7549bfa2ca`|
|[results/vllm_service_results_run1.json](results/vllm_service_results_run1.json)|1076|`c55442f2827d61e029488e5fa77d2213c211e83cd3ac19559e11bf7549bfa2ca`|
|[results/vllm_service_results_run2.json](results/vllm_service_results_run2.json)|1076|`d4e9337d2a05a4112f140131628b0fb6b5789b656eaf89302904d281a2fe32fa`|
|[results/vllm_service_run2.log](results/vllm_service_run2.log)|39309|`82d2f857c8a4961b082f206ee502c4e8c44b82a061e3ea28983cc211ba664f74`|

## results/decision

|文件|字节|SHA-256|
|---|---:|---|
|[results/decision/7b-bi.json](results/decision/7b-bi.json)|45962|`0ac54e313f941eb22caa6bc66a0636c77167f41f05a80fc320813c6fdb8fd6de`|
|[results/decision/7b-legacy.json](results/decision/7b-legacy.json)|271515|`4eaccefb4c6b076663069b6ad805457ee72f2942337d1c92774faa1cdc36f23f`|
|[results/decision/7b-react.json](results/decision/7b-react.json)|104244|`4510cc9703b53614b135fda76adaeae10b7d44d800eb618b786348f83ae34170`|
|[results/decision/7b-std.json](results/decision/7b-std.json)|334317|`780f99911b0add8420ecb775b282670c8639471061fab6b989aecf77387206f7`|
|[results/decision/oracle.json](results/decision/oracle.json)|636|`fb941e445cab73ebc9acc3db6dd62e2963d5dc8752f4aaf2d4ba0f450b215747`|
|[results/decision/q05-bi.json](results/decision/q05-bi.json)|44873|`656b9fe921cc98326c665e074195f931dfd2449dcb77a160d4da108fedb585ff`|
|[results/decision/q05-legacy.json](results/decision/q05-legacy.json)|268006|`413ea4339c233d001e0817fc1b57f7e955a241541a294c09ca4b4632eb54033b`|
|[results/decision/q05-react.json](results/decision/q05-react.json)|104942|`03262371e377eda65916fd26ed84d1ae74fed7b898b8937a816a1a3af845e8d0`|
|[results/decision/q05-std.json](results/decision/q05-std.json)|323037|`a40add6f3019c56938e1d06b4611aaca476f48e1d7366062ecbb0eff0e2c594a`|
|[results/decision/smol-bi.json](results/decision/smol-bi.json)|44359|`279665ece0ee70b0b7cb918e3755daf3f6402c68fb69e525ced4552bedbf5fa2`|
|[results/decision/smol-legacy.json](results/decision/smol-legacy.json)|266573|`a9fe4d8d7556a6a5486be4c05fa5b8bc350102d552dc395be4088fb4b056cc0d`|
|[results/decision/smol-react.json](results/decision/smol-react.json)|103935|`e5d9ba7b05941ec27b149b172b2c0b36b31adb5e4d729b8d84badd830c53334a`|
|[results/decision/smol-std.json](results/decision/smol-std.json)|321223|`7966e67970e76532b2a1f8893bc52e2e6533317b30e73d752820c058b033cff1`|
|[results/decision/summary.json](results/decision/summary.json)|54584|`dbcf214f9bcaa6e02842bb659c2b9596b95028a49ac76c1766bb8634ed62d748`|

## results/dispatch

|文件|字节|SHA-256|
|---|---:|---|
|[results/dispatch/README.md](results/dispatch/README.md)|16363|`c30276605591e5ff95cf0820d78bda9f14e993f534e57d67ee8e19dc56bff549`|
|[results/dispatch/ablation21.json](results/dispatch/ablation21.json)|89405|`5af086b97c85313af0956d18c56e612c405a527e18b2dc4e0bf9a94b9b491236`|
|[results/dispatch/audit-smol.json](results/dispatch/audit-smol.json)|110|`ed7872a7d97baa985cba190f40ef95b7b71cab685483926ab038f2a7292eebdc`|
|[results/dispatch/audit.json](results/dispatch/audit.json)|9939|`23673efd080dd393466b81d6b9736333d9681e167ae707b8d659fd6ebc00513d`|
|[results/dispatch/audit7.json](results/dispatch/audit7.json)|461647|`c3827beb63067a335ee85a19c351f34dfad11a6caa519f4f54b3abda467c4496`|
|[results/dispatch/bi.json](results/dispatch/bi.json)|145482|`0ef4d41c622f0897f79d0150dddac197171597aa79dea90fb1483eae5162e4c8`|
|[results/dispatch/bi7.json](results/dispatch/bi7.json)|71923|`4456ac79a3d401dfad19d09e9a8495a4acced3e3e53f6883da57079de32ac0ce`|
|[results/dispatch/components.json](results/dispatch/components.json)|303839|`6e3aeea25bef66ba681b816151fc9e880cd93d13c10e33e1c780f51429b28850`|
|[results/dispatch/dir-7.json](results/dispatch/dir-7.json)|23214|`fd2c7e21907790ce400b79238911353b620718213a155ef41e57a6920d863d9c`|
|[results/dispatch/dir-q.json](results/dispatch/dir-q.json)|1179527|`a6bf1626db3ca7dfcc636832a61bfd3270184c56d45f2882f8eccaaa40fcc6af`|
|[results/dispatch/dir-s.json](results/dispatch/dir-s.json)|1121787|`523b742d2bdcecf8c6517d9c2c22b3f966c6b60a1462cfb35257b11674bb139a`|
|[results/dispatch/dir7.json](results/dispatch/dir7.json)|1448094|`2c45ce1752f15df3065cb6712c1f17bf4c9d31c1a692bb29fddb2760899818da`|
|[results/dispatch/environment.json](results/dispatch/environment.json)|25478|`316103c7f09264a15264293d999e1db58701e2ea4acdec34a85ec3e7f0a903d5`|
|[results/dispatch/fail21.txt](results/dispatch/fail21.txt)|227|`70048cff1097d2a43c08c7af8fa31408dc17b68dfa1125777e41fcd9bf7ac1f2`|
|[results/dispatch/frontier20.json](results/dispatch/frontier20.json)|26236|`451e2dea5143c88999bbc61816519871383dfa58f8d54505b3ae9d0680df8dad`|
|[results/dispatch/full7.json](results/dispatch/full7.json)|372712|`ceff66c3bf7c7065d85e8255c45559ae7306afbccc7e534a3cc56ff2cc8d3b8e`|
|[results/dispatch/geometry7.json](results/dispatch/geometry7.json)|29890|`1a3d493b7c5a3633371f442643d556de089c159511a10bf81c3f4e8d0da64101`|
|[results/dispatch/head14.json](results/dispatch/head14.json)|2040|`35f7e594e267c78cc3620d1c162a4eb59b4625de75f2f02c737dd28ce3186cd7`|
|[results/dispatch/hold.json](results/dispatch/hold.json)|9939|`7741b65d5033d04dbaac2b0e4ed68240dabc8ef9c9ecdc5701f8dcb075762add`|
|[results/dispatch/hold7.json](results/dispatch/hold7.json)|493063|`f136341f836a853017a93a32847ad2df603d948f1af13b841737d3187b811a4d`|
|[results/dispatch/lane7.json](results/dispatch/lane7.json)|675134|`e692dddfe48f1d6223b19935df65712dd2e087c7774878c5e1500fdc037b071f`|
|[results/dispatch/next-smol.json](results/dispatch/next-smol.json)|110|`bc6724b07fc6fb0bc800a3d4df616e8236cede7802c21219cbacdcb11356e26e`|
|[results/dispatch/next.json](results/dispatch/next.json)|9939|`a6af829cb1cd29e408fde7d6b23e88cddf581c22417ed86dfc5899ec39f5c006`|
|[results/dispatch/od7.json](results/dispatch/od7.json)|187885|`4e7bdb3ffc5dc271cea4c25a575077d520e7aa45407d4347261e279a4ec1835a`|
|[results/dispatch/operators21.json](results/dispatch/operators21.json)|426171|`14636cfaa8a823262e19b9b8bccd25a44c9b520fe16fb2a539b504ba8e95db88`|
|[results/dispatch/pairs21.json](results/dispatch/pairs21.json)|273830|`3ea55f6db53480fe3b22864de2330acd6e830a078a2015a8ee0e5fc00275ac40`|
|[results/dispatch/post7.json](results/dispatch/post7.json)|458028|`2ef588f96204aeebd7465b986d2de02ad206df4f03a61c0850b39cf4d9cbb6a1`|
|[results/dispatch/protect21.json](results/dispatch/protect21.json)|908752|`96c3797f737e6b9d75d47468caeb7dcddda170b23c74a535ce0ea321d8e45d47`|
|[results/dispatch/q32.json](results/dispatch/q32.json)|945376|`1946875e9ce7402b14c91a57472e512de1a85b280d9ac5f4be0b6dcd28f44d91`|
|[results/dispatch/q64.json](results/dispatch/q64.json)|929647|`ee445d72ec64ee549f0e30db7ed1433b3a37c0dc31a62d9b95fbebe052561dcf`|
|[results/dispatch/queue.json](results/dispatch/queue.json)|1943962|`54c732fd3646c06a7d8231a4d463542312622959beadcf7c7a013bfae14dc5e0`|
|[results/dispatch/queue7.json](results/dispatch/queue7.json)|487247|`f960d09498894ef248783876c6a7de00add4c9be0559976e54d84271d539ffa1`|
|[results/dispatch/reduced.json](results/dispatch/reduced.json)|17078|`e1e2d615eb45ca4ff34b2d38dcb5f7642ddfcf0adf7a207c756a0ab343584683`|
|[results/dispatch/reserve.json](results/dispatch/reserve.json)|638007|`1dcc0b00bef4246e8e6471558df4f92851454da2d9872c6cd81efc0fdff32ac4`|
|[results/dispatch/s32.json](results/dispatch/s32.json)|106869|`e9c46f05a20b35bf51a6ae1d1686ebcf27328efde445dc2295809ce85adbc0aa`|
|[results/dispatch/s32b.json](results/dispatch/s32b.json)|907900|`da674447fa56ff89dc4997e4f45626cff17d932148c0d08778259a88d7a120db`|
|[results/dispatch/s64b.json](results/dispatch/s64b.json)|893198|`4532d117b76d086a5cc40ba6cb6c64d798b8aa586a7dfc965e734afc52eea086`|
|[results/dispatch/scale.json](results/dispatch/scale.json)|41836|`1f172433d6f92df37570b514cf3364273dc183cd4356aca4baba81dd3dfc2539`|
|[results/dispatch/scheck.json](results/dispatch/scheck.json)|106901|`e6b16f9333f14c94f61cf4b173b20ac962bdc8e5fc6dda252a5ee768c1a4e82d`|
|[results/dispatch/serve22-q.json](results/dispatch/serve22-q.json)|1381985|`4367e6a0f8bad66df7077314f563c98d20fbb62ab1dd639aaa0b5038b0fb41c7`|
|[results/dispatch/serve22-s.json](results/dispatch/serve22-s.json)|1296773|`518569e2bdf06ae95082d52ace990f67c0be42ab7472e11f19602bab2d173e9c`|
|[results/dispatch/serve22-smol.json](results/dispatch/serve22-smol.json)|110|`7d8c15dd4e15a294e4c6d14e645a9c51ebce00ad9a84dc6689eac7c3bb9ff21e`|
|[results/dispatch/serve22.json](results/dispatch/serve22.json)|9939|`e0e24f69aac8d2ac4d3fc4e2ef5b11c9a2ebf123bf560ead6d97f0f8167cbb5c`|
|[results/dispatch/short.json](results/dispatch/short.json)|479022|`01c4d5c09f0006196f6c6ceb016b819886c47c4e4c223429911ec5d945b265ca`|
|[results/dispatch/smol.json](results/dispatch/smol.json)|442318|`40ad4714da662f07437ab00d5b528ecac7fb0cf5e7230d16800fbf42301bc0de`|
|[results/dispatch/stop7.json](results/dispatch/stop7.json)|144971|`f6eae99df5686287d077652ebfbcbf6a0cd01c1779d701549d9a86834538d906`|
|[results/dispatch/summary.json](results/dispatch/summary.json)|57769|`b45d1b97f273c09786b1a891916ec83d6b81872b61d51a2987f3ee04cbf35191`|
|[results/dispatch/tail.json](results/dispatch/tail.json)|522396|`b46397289cea2dee7595be39ba4ab77cca3b12ada61f15dd2c07c138e2bd954b`|
|[results/dispatch/transfer22.json](results/dispatch/transfer22.json)|45722|`a59786670699c6654216030459171108050df6b4fa2a236bfc2ce62fbca03069`|
|[results/dispatch/trial-small.json](results/dispatch/trial-small.json)|9772|`bc99157f7f97073d8284056d6dfe796990d90855f02dae6bcc628727f7e091e1`|
|[results/dispatch/trial-wide.json](results/dispatch/trial-wide.json)|9772|`1a59cd3637175e0c05f45779ed297a81d1606df1fc6d38532b473042c1518261`|
|[results/dispatch/trial.json](results/dispatch/trial.json)|928634|`069d55404439a75b58d835474bde82127acf3276403dc8600dd98385f24b25a5`|
|[results/dispatch/verify-meta21.json](results/dispatch/verify-meta21.json)|79|`af9029d4f3f5b2ab87b60c8833db142f44feee93a827fa0a192a48030dcb7265`|
|[results/dispatch/verify21.json](results/dispatch/verify21.json)|271367|`1832f10387544d7f04fa4fa9286fffd108b7b11481baf0b954efa23620e7d353`|
|[results/dispatch/wide21.json](results/dispatch/wide21.json)|908820|`a5f47a817abe15114a8a8324fa2b0a491ac7770c78986a08ed355635c46fae83`|

## results/engine

|文件|字节|SHA-256|
|---|---:|---|
|[results/engine/Qwen2.5-0.5B-Instruct-40.json](results/engine/Qwen2.5-0.5B-Instruct-40.json)|137030|`8b218e0b07f896f109967b9bf3d3a0ed756ed88094269975dfaa769b15fb4e0e`|
|[results/engine/Qwen2.5-0.5B-Instruct-64.json](results/engine/Qwen2.5-0.5B-Instruct-64.json)|60969|`2fb9fd0580e0af822f80a23fab2da0496de57db5c74d7810e6d769a53807dd9b`|
|[results/engine/Qwen2.5-0.5B-Instruct-batch.json](results/engine/Qwen2.5-0.5B-Instruct-batch.json)|108250|`740bc96c1963451f420bd406fee727d3e010aa1f72c35c8d0b95b59f292cf49b`|
|[results/engine/Qwen2.5-0.5B-Instruct-retry.json](results/engine/Qwen2.5-0.5B-Instruct-retry.json)|13347|`ef99e25cd95681a2e8c0fd48727bc5395068c44ec54c43bc0cdceb87c76406ed`|
|[results/engine/Qwen2.5-0.5B-Instruct.json](results/engine/Qwen2.5-0.5B-Instruct.json)|294661|`35ba802d77b76c01c2902e9b6a7c444c7c999364cc8a6b0c5b53dec8e30676f2`|
|[results/engine/SmolLM2-135M-Instruct-40.json](results/engine/SmolLM2-135M-Instruct-40.json)|131213|`e572dfee20455bd67cc65f6d7bf8bef6e221986a32e8abe3b86834bde5f43164`|
|[results/engine/SmolLM2-135M-Instruct-64.json](results/engine/SmolLM2-135M-Instruct-64.json)|60771|`a38414459e43a22d03135a0d6027961847cad61313cd2393a223d5b1dd14210c`|
|[results/engine/SmolLM2-135M-Instruct-batch.json](results/engine/SmolLM2-135M-Instruct-batch.json)|109682|`231f7647e1734a384f4ec3bc4730f995dfb8d00244ba586e8e6bb97f224b753d`|
|[results/engine/SmolLM2-135M-Instruct-retry.json](results/engine/SmolLM2-135M-Instruct-retry.json)|20603|`92b3cf8e48c3e95b893e3fd4e85b05ab259907249a1f89b50fba91f2d8dab484`|
|[results/engine/SmolLM2-135M-Instruct.json](results/engine/SmolLM2-135M-Instruct.json)|272083|`3dbb88d08f9cb214b968920e377e703faa7879dc45ac60949c02b10a4d592c55`|
|[results/engine/quality.json](results/engine/quality.json)|1222|`38b31b2ec2fed660320a52349955a2f2b9945d0bc0549874a58a917189250f4f`|
|[results/engine/summary.json](results/engine/summary.json)|55391|`fdcd54a5e31ebcf5599b32f81c22768e655aea4510186f2f4c0e558b5261b787`|

## results/frontier

|文件|字节|SHA-256|
|---|---:|---|
|[results/frontier/README.md](results/frontier/README.md)|2568|`66e4d20c8f34798285b4560b9f10dc74532d571a9450fab30ba5280f0847a046`|
|[results/frontier/environment.json](results/frontier/environment.json)|4091|`b5218b3e6674370a6b520a1b72c3ec54824a50cef007e8bd1a0f4cdb578c4d59`|
|[results/frontier/oracle.json](results/frontier/oracle.json)|645839|`9ca4f9176e67fbe69051d466451f90fa7e9ee4f0239b666c32516e84862c7d7e`|
|[results/frontier/summary.json](results/frontier/summary.json)|29607|`29287240bd5885e154770406c2a2087e9fc501e7c090e90d5c0c93003a06a669`|

## results/guard

|文件|字节|SHA-256|
|---|---:|---|
|[results/guard/README.md](results/guard/README.md)|4969|`7c876f0c39a7eaff8dbb1b21c5f68c264475035dddb6f344df6e674ce97f88ff`|
|[results/guard/bi-small.json](results/guard/bi-small.json)|283686|`b2196df7733cf5f162ddd6e592fc393ccd642d763e341ef85d93e2d1e934fc1d`|
|[results/guard/bi-wide.json](results/guard/bi-wide.json)|296079|`f319941e12acb65034d8e19a7e5ef74c8d06c6be83f3c7a4239c906d240e8f4b`|
|[results/guard/bi14.json](results/guard/bi14.json)|651897|`fa13f5968bf90d616cd7bf61555ed658a615542ebe464c2f5e88901b214aa698`|
|[results/guard/big.json](results/guard/big.json)|668110|`0ae33d7467d6aeade96df448e5534c451b6f705db126f215309a4562b19ee346`|
|[results/guard/bound-small.json](results/guard/bound-small.json)|302242|`9f1b8cf654f518e85d1391151375c8ed60d36fc0fbec9cf07ba7ea679f3998c6`|
|[results/guard/bound-wide.json](results/guard/bound-wide.json)|322352|`818f10923918645f252fa30e3524e50baf50b63305acbaa07272504209a96e4e`|
|[results/guard/bound14.json](results/guard/bound14.json)|962304|`e5977aaf94b6bf300603bf7ab7e91543977f8eddabe783d57563bf673f22351e`|
|[results/guard/diag-small.json](results/guard/diag-small.json)|423573|`80b5cf4b39c01db87fc3c74ba14bcde6de79ea767dbad39e0dcf801903188008`|
|[results/guard/diag-wide.json](results/guard/diag-wide.json)|665435|`b7f60b0b0dfa6a30ee5382274dd23c3954bafa4f596a5d602e40a07d9bd876c2`|
|[results/guard/diag.json](results/guard/diag.json)|1250142|`28e31517b237d3cd69cfc64d421f5aae3af559d99835d034d395abd9d8f032c0`|
|[results/guard/engine-small.json](results/guard/engine-small.json)|591188|`4536083de706e82a3497ae7c16c48af10f237d33df5a90a92f603d9d80e7e653`|
|[results/guard/engine-wide.json](results/guard/engine-wide.json)|625253|`19555dd0d63cce2ebd2d728848c82a1b27dcd610e76f8bd28c18ef2c192115ed`|
|[results/guard/environment.json](results/guard/environment.json)|4307|`85b2dd91d8b638bf6a8770fbff7fb0c8d81e4cc053aa57633145258cab77cb6f`|
|[results/guard/fit.json](results/guard/fit.json)|624077|`0c07f53713856fc015b800fdef7110bb8fb0de2fe2577b9e9804be858881b8ea`|
|[results/guard/fit14.json](results/guard/fit14.json)|646453|`779a8fc4b1e7ef6956be31793f1688c08bee412b2e9fb3dc66942411de6b2976`|
|[results/guard/fresh-small.json](results/guard/fresh-small.json)|19460|`f849b7048523938733bee54ba8373474ad4d138424019bf49b4c6a259290cecf`|
|[results/guard/fresh-wide.json](results/guard/fresh-wide.json)|19460|`fd023d303e79824c0ec775276a26d914cd64b3ced78220739ea850531436ff24`|
|[results/guard/full.json](results/guard/full.json)|623705|`21a44f5f51421ba7ed24e05c7a45a7df69a96b4ad0e2adec27494dba34be65db`|
|[results/guard/full14.json](results/guard/full14.json)|646391|`80245c8bb0a0b666ca7018b791e1eadd48f5028e78919cbb4138a25d10284200`|
|[results/guard/hold14.json](results/guard/hold14.json)|1190915|`40e02426141d88dfef2845a72161a5c99bb4cc833ca90a6640be42d22fc88f43`|
|[results/guard/http.json](results/guard/http.json)|1253906|`a7a8a292d436712d736de4075f467d7049ff5f344f186613e1390147b3b0b953`|
|[results/guard/layer.json](results/guard/layer.json)|715298|`05ac0481a2ed8d7bfd26d0617b523c7f92d603e113722e3a3a70ffe2dbe701f4`|
|[results/guard/layer2.json](results/guard/layer2.json)|767540|`9025688b623f15478e0313ce1ef3c39f3f95cefe0796971e09cec8bbeef0a85e`|
|[results/guard/miss.json](results/guard/miss.json)|667783|`0b5918e8e052894fcf286a3fee954f9b1c7e81dd480b950a23829e2eb7f2375b`|
|[results/guard/new.json](results/guard/new.json)|1727414|`c7329f236f97833742abed6b2a504bcf76c5c54c059156d701206ac76e225281`|
|[results/guard/old.json](results/guard/old.json)|1189312|`409a9923a65ef1346976c2f431f76b8e84af74c25c7df9e2fa54594c99046be1`|
|[results/guard/qa.json](results/guard/qa.json)|9939|`98c5b70d95bc888983fa7895cc0a0ebd7c37b161918a62c75b2303ca02311236`|
|[results/guard/qa05.json](results/guard/qa05.json)|614840|`da879606e99e4a539268f2a956f5d57d517492e590ac025bcd471fd8ea8977ea`|
|[results/guard/qa14.json](results/guard/qa14.json)|630455|`fb172864f7e4889ee5411156793a47f8872c8a7173aa2dfdcd2e0dabdac15faa`|
|[results/guard/small.json](results/guard/small.json)|19466|`a73c371129e2e282cd8696594324f627339c4a357181b03c15c75171a70a5404`|
|[results/guard/summary.json](results/guard/summary.json)|128864|`fd9650227d9a0ba2793d4b27a72e99aaa0c0c9945a3bd79ebcea7c860461b347`|
|[results/guard/test-small.json](results/guard/test-small.json)|735666|`11e479bb130abb9bba77892a07c13f53ec93cf3ab0eca06d5459385ff698746e`|
|[results/guard/test-wide.json](results/guard/test-wide.json)|787787|`1461fa6df4e81b830f9499870b88094d5504961c2b14bb86ef1bf0901975f575`|
|[results/guard/wide.json](results/guard/wide.json)|19466|`201b43648e29ad32af20ff87e452576f52eb5ea0164e8e6162f9ba1e65e64ed8`|

## results/kernel

|文件|字节|SHA-256|
|---|---:|---|
|[results/kernel/7b-http.json](results/kernel/7b-http.json)|247054|`f93d0cc223b2aca1578d89be54c8d18684a350d9009de02e3bd08f2799e58d3e`|
|[results/kernel/7b-pairs.json](results/kernel/7b-pairs.json)|978691|`87b1ed1246d327c6609c9473411b66bed49e7379367e09652493bde7b2b93e15`|
|[results/kernel/7b-rank.json](results/kernel/7b-rank.json)|1093142|`616522edf6ec5c63d6f83401cefa4a6f0b88f2ac835496452dc4fbfb736d6860`|
|[results/kernel/7b-verify.json](results/kernel/7b-verify.json)|135821|`adae398957809f4b69669fb73c17f51b7bc58b3237123bf61443708f03b87c27`|
|[results/kernel/7b.json](results/kernel/7b.json)|108782|`34a98122f27e7116e2d8a64000e0b0d1f3bd45388ffdba579389601f90cd39c4`|
|[results/kernel/arrivals.json](results/kernel/arrivals.json)|898|`fb9ebee66bb2a7c4aef509fd3c2f1652d520603a70234c621762a2e53ec8e201`|
|[results/kernel/awq14.json](results/kernel/awq14.json)|443422|`817246a4939ea253da1e98ecaad5a9756276ded8a11e3fca05429c6c63ff7677`|
|[results/kernel/awq32.json](results/kernel/awq32.json)|451922|`d5eaaf31cfe6a55140cd87f0318670dbd59025934f143e0fa01a0fae9076647a`|
|[results/kernel/lane.json](results/kernel/lane.json)|95582|`b56315aa8b06df72cc65d9c1059da02862748355a3f605fbb39462f3c07ea5e9`|
|[results/kernel/q05-http.json](results/kernel/q05-http.json)|240240|`2a0646b21c04e002951683f30e3bcdfdd33a5869ed3f278f78ac52b173f65f83`|
|[results/kernel/q05-pairs.json](results/kernel/q05-pairs.json)|954117|`81bd5b199c04dd5de31c0c401cd1ad8eb71cedf062a66c9e2b4ca83107f19c05`|
|[results/kernel/q05-rank.json](results/kernel/q05-rank.json)|1078893|`aca5895df4c1656ecf8b623a69e121d93ecab464a4de3305a0244ad8363dc670`|
|[results/kernel/q05-verify.json](results/kernel/q05-verify.json)|144242|`4f1a1971a44f830de73241f9550e9ee3c676793f16c0b4430ab392e221d06114`|
|[results/kernel/q05.json](results/kernel/q05.json)|105563|`c1df375d4b9c70834e0319d0a31798c86624dad3faba1cac5f595d7c48e8a17a`|
|[results/kernel/smol-http.json](results/kernel/smol-http.json)|234615|`f0810862486613cf86a6f682d61a11fb0924fa77624d96148d3a2680a10630c8`|
|[results/kernel/smol-pairs.json](results/kernel/smol-pairs.json)|934751|`2b12541bbd7c13864357413db070d2af321b9313aa9540fe5a14afba0b0ec1a5`|
|[results/kernel/smol-rank.json](results/kernel/smol-rank.json)|1055428|`23c89ee011c4d0ee857c43d779244b7ae4147bc0df258ecefefcaf70f731764b`|
|[results/kernel/smol-verify.json](results/kernel/smol-verify.json)|136534|`2e0c0d29d8edb004ee10dfd2247e929d94a831ae8f5230b8c4fbbfaedbe67560`|
|[results/kernel/smol.json](results/kernel/smol.json)|102742|`a21a85eee6ea1ee0d313c249ecb35effbc1fc978ba816c9ac7c1d04e20a5d837`|
|[results/kernel/summary.json](results/kernel/summary.json)|57091|`ffff2c8128dda1ae4c862621835316f4ad12f5e55ecb299526c9bfe7dacd10bc`|
|[results/kernel/trace14.json](results/kernel/trace14.json)|29680|`08ff687acbb342584de78da6fa76493f09ccd4bc13f167a9002edb72789e8553`|
|[results/kernel/weights.json](results/kernel/weights.json)|5781|`91bff42162caad901f8ddc45fd5a752636137fb451a5bc644b377fce1eee7d3e`|
|[results/kernel/wide.json](results/kernel/wide.json)|566513|`90462c40cd6e39e41158b147c115d0b826aed0ce19b9c2024b04729b1afff550`|

## results/online

|文件|字节|SHA-256|
|---|---:|---|
|[results/online/7b-bi.json](results/online/7b-bi.json)|122035|`56eacde04344220cdd306b4dddc1dc671eb505fb5d14d2eb205c01a98e15900f`|
|[results/online/7b-std.json](results/online/7b-std.json)|512306|`6bfa0950e5e03e8aeaa859616dbd7f4747196466168441a0398a0e58bbb4d3b1`|
|[results/online/7b-wide.json](results/online/7b-wide.json)|122042|`3583538c0aa38a1ceb26471022ac8ada014b53032716eab3c58caccd0bf6180e`|
|[results/online/q05-bi.json](results/online/q05-bi.json)|121257|`800d18f3cec618bc703f7777c48995db15d56cde5dcc4a28e4bed3796774660e`|
|[results/online/q05-std.json](results/online/q05-std.json)|509571|`38a03ad48061ad5d113e3ef930290a0758bd958f0458a4ca9039732f248983fb`|
|[results/online/q05-wide.json](results/online/q05-wide.json)|121330|`78535b84823004a54249c4015739965435bd2653818b8b15a8d7b40c1fe8b437`|
|[results/online/smol-bi.json](results/online/smol-bi.json)|118684|`c7ca2eaf89f46d4082dbd5b48fac65102d41c4f085e243b0e242f46a202e24e4`|
|[results/online/smol-rank.json](results/online/smol-rank.json)|277003|`36c00d5bc1a6a392e6f7f95efada01be6bc60f73c2d003689b1e9c5881cd7cf4`|
|[results/online/smol-std.json](results/online/smol-std.json)|498667|`448085bf12f3b9b15a85b7ca480f4c133ae4256cd070b4d2fcbd9a8ff8a55478`|
|[results/online/smol-wide.json](results/online/smol-wide.json)|118653|`b128621aa6c11ad135cab66ea0a64cac34ca6bb08e5c977a93504a43c70b5a7a`|
|[results/online/summary.json](results/online/summary.json)|17166|`e0b622e78bab0ec5d6b4b7172abd63c57a9c2f94253f69ed561f064300064483`|
|[results/online/targeted.json](results/online/targeted.json)|13312|`1e95234771cf7a612d4a78c8c3facc71dd3b5bf9fcba81ff8139db72da61f675`|

## results/operator

|文件|字节|SHA-256|
|---|---:|---|
|[results/operator/7b-bi.json](results/operator/7b-bi.json)|59437|`bd7ccf6de226cccf448fe6016101c2616ee15957029bdc98cdfceae0d36d6eb9`|
|[results/operator/7b-op.json](results/operator/7b-op.json)|47199|`bf537f2647d17adfe6cadc0e55cfcde0e40d9d941ee3ad899db57a0327042015`|
|[results/operator/7b-precision.json](results/operator/7b-precision.json)|6563|`03e8b56c77407eb1a200064815a233b2a5fa32abb5785d42fdd2e6b554d921e7`|
|[results/operator/7b-std.json](results/operator/7b-std.json)|183749|`aa31290b31421f42ad3c4ec33f3c5818d47c86325c2cfae2cfbe593fec9905f6`|
|[results/operator/7b-sweep.json](results/operator/7b-sweep.json)|150792|`4b9afaa5f1b32970384fefb25afc8799fad88265c113a1a8c98814f8a2ec7b7f`|
|[results/operator/op.json](results/operator/op.json)|49120|`36cb2dc765523055d9f3ece644e72ade3db5ba2d4f3300819ade92bd44b405ae`|
|[results/operator/q05-bi.json](results/operator/q05-bi.json)|59031|`305af95d14d1b6c31f5f5b449ea1fa6553ddeeab014bfe1a13486dacfbd45bde`|
|[results/operator/q05-op.json](results/operator/q05-op.json)|52865|`895bb760981de4b81c0a083e3ab9c5e4bf1777d06be82ad8b48c4bda587120d8`|
|[results/operator/q05-precision.json](results/operator/q05-precision.json)|8452|`0ee55a383362de87ed179d368b29c596d358a9329ccd526af44ba385ff0940ef`|
|[results/operator/q05-std.json](results/operator/q05-std.json)|181793|`3a16146e753bb708a865a60b5396e6cf0a20a2d66365e8d599aa036ef488d4e7`|
|[results/operator/q05-sweep.json](results/operator/q05-sweep.json)|127396|`dec56127e941646b92106e2fd4ae45fa445a8c6340d548e476cd9a65915aad6e`|
|[results/operator/smol-bi.json](results/operator/smol-bi.json)|57579|`af765c322565b4088f4e13a9c9c21d50aa49100dbc0241ee59af4b0b5f26a8b1`|
|[results/operator/smol-op.json](results/operator/smol-op.json)|14204|`22081cb5edc3c15890ef056036088efc261a698a0b79a5ec213ab1cbf4c458fe`|
|[results/operator/smol-precision.json](results/operator/smol-precision.json)|3179|`734aced4370f2743b52e330da3c6ad9723ae87069d5b2bdecb0e44d57068090c`|
|[results/operator/smol-std.json](results/operator/smol-std.json)|177786|`f43ba90322404255f04b5c589c854d664a269ac14deda01ebdd360e10ac255b1`|
|[results/operator/smol-sweep.json](results/operator/smol-sweep.json)|153031|`1ca2b4d0345cf420b98014ca6d335fdab53d8923c771120408526369cad2a328`|
|[results/operator/summary.json](results/operator/summary.json)|49912|`29a500468cef99fe9b5198a47540d15aeeabb6585452c266f02b9c58b4376812`|

## results/placement

|文件|字节|SHA-256|
|---|---:|---|
|[results/placement/all.json](results/placement/all.json)|1306971|`89bfd3f5e1db1ea9d06334964e28de72c98967b86c5312d5e73e61384847fb4e`|
|[results/placement/case.json](results/placement/case.json)|79355|`a8a4dc21547a0854cbcd20340dbbe1065c1b8c0ea036ff2bb6950c9a9d28334b`|
|[results/placement/coarse.json](results/placement/coarse.json)|450145|`e2af5e29f6521294c6a4be058dcf3ecaab17509b6eb7e146f7a066e311382743`|
|[results/placement/hashes.json](results/placement/hashes.json)|2251|`e069de27228f71584893cb974b350b750d3881b68ec0d22e1b5bec91ecb21b8c`|
|[results/placement/pilot.json](results/placement/pilot.json)|452338|`62d8a09cb7edd653fc7d296097ed5112985b1be7333734623e965c5dfada6128`|
|[results/placement/reduce.json](results/placement/reduce.json)|15840|`7ea0f9f899dc6f5c225cd49e0ebcf1e1704e88e330c3731fc309525b5a637a41`|
|[results/placement/summary.json](results/placement/summary.json)|32395|`894ad355ac3691d3d5955ff6438348057c234627e385e35b6a18b29260103920`|

## results/probe

|文件|字节|SHA-256|
|---|---:|---|
|[results/probe/7b.json](results/probe/7b.json)|383618|`c719a621060f1a742688763ad29716f494ab78bd765eeed9174a9e0402588412`|
|[results/probe/attention.json](results/probe/attention.json)|100224|`509da2a6035ff1f7ea05030b9217a2071d66a3061cb9d41aae9a2ba6cb7e252f`|
|[results/probe/probe.json](results/probe/probe.json)|202544|`a1617f11901c73bf1d920e8e4602aefd878aad65b965d870c0910660f7db2f01`|
|[results/probe/q05.json](results/probe/q05.json)|371737|`a75f8666211d0795d0ada1e04f58f0f1282e0bdabd4a9f553ed7e8b1a7a83c5f`|
|[results/probe/smol.json](results/probe/smol.json)|368428|`df6d325c9b831bccf13d3d7b61c3bbd29306f20201bbce03d8d8754c28e6d12b`|
|[results/probe/summary.json](results/probe/summary.json)|34271|`1300f6ada06b5f70cae858631b0008219218c90086c39104d6fa9148adf95340`|

## results/probes

|文件|字节|SHA-256|
|---|---:|---|
|[results/probes/cross.json](results/probes/cross.json)|863898|`258bb39a0d489d22ef13a161f6a96bd34e2ed432173d6d091f7d008a036f40cb`|
|[results/probes/environment.json](results/probes/environment.json)|1109|`485675c539d336bb0b969561e1712d6f57f4d23b358ba5ad0c6cc44d708d3018`|
|[results/probes/inputs.json](results/probes/inputs.json)|9754|`0a548496557e0f917dd9eee072b7f4ab5d97b0059904cba8cdfd6f18dcba63a6`|
|[results/probes/live.json](results/probes/live.json)|1419956|`ef0a4da4817a505afd7ddfb969b3c754b090d023352eabbb34de045e1b5ca0df`|
|[results/probes/repair.json](results/probes/repair.json)|652064|`faa61750125b80f9c5c3a5e8b6400fd5bba9854a6369e3e712d97f922cf35177`|
|[results/probes/repair2.json](results/probes/repair2.json)|652096|`28c7734ea5483b80f121a512b04dea985bc50f85637c7bbeefdba7c68ec3a3d8`|
|[results/probes/screen.json](results/probes/screen.json)|1044242|`2c48a9a0764544fc10af3d360e0b32090a25b4d2af1002b7b08bb5d7c002cf43`|
|[results/probes/summary.json](results/probes/summary.json)|18481|`9f6c298745f5d9c9e0d75b78a12e0f6853ed12fc417c21e72e966798508e896b`|
|[results/probes/timeline.json](results/probes/timeline.json)|732802|`bf9454b95b0280783816dbc535432368d77c153f74570b7dff16336cb6d5cad1`|

## results/risk

|文件|字节|SHA-256|
|---|---:|---|
|[results/risk/7b-bi.json](results/risk/7b-bi.json)|102815|`596630f233f75651461f28f779647d942589981e55d0d438a009abcfdf565c6a`|
|[results/risk/7b-fit.json](results/risk/7b-fit.json)|89941|`0c913cff8d13d0585cb4bc8f6ab62bc65afc9db8a2f4c185f66589afbbc722bc`|
|[results/risk/7b-fresh.json](results/risk/7b-fresh.json)|280114|`e0e1299dc219e5d3b48d0acae5df94aeb6a1928c49e00d4545ae3470660e40ee`|
|[results/risk/7b-normal.json](results/risk/7b-normal.json)|345388|`9e271bb30c9c870bd886ed289447c98d0ea01a59b9842ccde6cdf7adf280f361`|
|[results/risk/7b-sparse.json](results/risk/7b-sparse.json)|274310|`4920e793b3c840db853cfbd78c17f71f01c6ade8047749704505cd276b52f189`|
|[results/risk/q05-bi.json](results/risk/q05-bi.json)|100099|`8d86aed56e32861ba5b0b6d9d0c8cb5f2285f348301fc2d1e6e776dbc278eca5`|
|[results/risk/q05-fit.json](results/risk/q05-fit.json)|87965|`c9964c441072e99a2261f48107630ad155d666fef21dd76bf2bde52bf89a8997`|
|[results/risk/q05-fresh.json](results/risk/q05-fresh.json)|274551|`64a821669cfdc0f58388f76a09442d81bd06deb45ba7fc34e0b0682341b3887c`|
|[results/risk/q05-normal.json](results/risk/q05-normal.json)|337069|`8a2f3c4e49ed7ab4fd785611a729671699b2a239d23f153eedd6de8a835fd79c`|
|[results/risk/q05-sparse.json](results/risk/q05-sparse.json)|272801|`a0a503dd5d27c484f3daed96e1f9d01ee273473767ccd8944c561f28ccb75b39`|
|[results/risk/revisit.json](results/risk/revisit.json)|283660|`a2f136cc0f3a4a3557e9fac1c45051a05b03c5caae664b835de9158d0a54fca7`|
|[results/risk/smol-bi.json](results/risk/smol-bi.json)|99063|`4c887efcb2ed289535d8f6c9566a22bc1bc20c9ce9e00d89b1b497c4248f7526`|
|[results/risk/smol-fit.json](results/risk/smol-fit.json)|87350|`99f51fb46abfe81b6ab3416cc3c7c7a39c9192061ba6428fcc2e4fa66331c963`|
|[results/risk/smol-fresh.json](results/risk/smol-fresh.json)|266580|`27fd66d343a8b26e345d8d98ce5a6156d0d01cb468b0f55f2b48764d2f37be56`|
|[results/risk/smol-normal.json](results/risk/smol-normal.json)|334540|`14e1cdbb91ae7f10d80ce1f694e651223d767add97b8af1c79b2a05c7b6f04fb`|
|[results/risk/smol-sparse.json](results/risk/smol-sparse.json)|261371|`51861a8190a68685125ab062811c9f1ca9f4e29722da1797e12930a524d3c8a7`|
|[results/risk/summary.json](results/risk/summary.json)|155335|`2948b0b8bd7181dca7dc71d8a20efde8fb59b4e096bd8c38841ff61aec9109cd`|

## results/rowtest

|文件|字节|SHA-256|
|---|---:|---|
|[results/rowtest/README.md](results/rowtest/README.md)|4753|`b9bd3cf6b88c89b0fbd4a635f7e64371dfa28956bf48a92c5908d7b8054d4727`|
|[results/rowtest/environment.json](results/rowtest/environment.json)|1662|`1b6a09c8bcb0f7d128031ff38955a1d62213136752b78833ba8e289a0c89e3eb`|
|[results/rowtest/history.json](results/rowtest/history.json)|270940|`dc5bfdf788cf7a298504e8cd5bf99dfa097ed327ddbeaf6ff50f5988b42473db`|
|[results/rowtest/http.json](results/rowtest/http.json)|978595|`6422946ba58820041f9d4d81a8cd5d97a7c82be97e371307f3de04355c9e9b65`|
|[results/rowtest/packed.json](results/rowtest/packed.json)|37096|`4baf1771db35c7eb40c54b04667e91ffa8ca3a2985b6adeb8aef1ef17d68ea51`|
|[results/rowtest/quality.json](results/rowtest/quality.json)|68253|`6a2c098b6ba71cfe8936db13caa41a637d0688bcaf883d6dce2f2a77275d0c2f`|
|[results/rowtest/rowqa.json](results/rowtest/rowqa.json)|9939|`76b96e1097c9a0b59a9432375c64894057150c4b97218a820e27ede24a018604`|
|[results/rowtest/summary.json](results/rowtest/summary.json)|38204|`7c68672a4d5f8a5f3750d9ea7a13e97f11039b596bd5d743e7f36fa7c3052706`|
|[results/rowtest/width.json](results/rowtest/width.json)|79558|`b46847ea334daad20f38878aaba5e11c9cbdc4ad5e5f56de9f5461937509f5f0`|

## results/shape

|文件|字节|SHA-256|
|---|---:|---|
|[results/shape/Qwen2.5-0.5B-Instruct-queue.json](results/shape/Qwen2.5-0.5B-Instruct-queue.json)|38831|`dd8eeb7ee5e3e2305116794fb3e2eaab15c7dd2a1ab11f2c896b13f710e90050`|
|[results/shape/Qwen2.5-0.5B-Instruct-ready.json](results/shape/Qwen2.5-0.5B-Instruct-ready.json)|27984|`84d4fd2eae65fda2af8a378ed415f60f2c00dd40f5d032ed0e127b456dfcc1f9`|
|[results/shape/Qwen2.5-0.5B-Instruct-sweep.json](results/shape/Qwen2.5-0.5B-Instruct-sweep.json)|30682|`6a7ca943f08a07b0be441d47149ce463fbdb18295415f6711385ac710443f365`|
|[results/shape/Qwen2.5-0.5B-Instruct.json](results/shape/Qwen2.5-0.5B-Instruct.json)|52713|`b6a9d7f3462f89775aae0be8db69a60ca411f0b717386b1ac799f82219d8c94d`|
|[results/shape/SmolLM2-135M-Instruct-queue.json](results/shape/SmolLM2-135M-Instruct-queue.json)|55595|`72d7bdaf9c6fc1a177391256a00a9be7378421a57c788d001bd2636529d7a755`|
|[results/shape/SmolLM2-135M-Instruct-ready.json](results/shape/SmolLM2-135M-Instruct-ready.json)|44310|`0744320f4f854d51925b8c46f9013a1f2434b51c496f7f6e2a35d1fa0f1c784d`|
|[results/shape/SmolLM2-135M-Instruct-sweep.json](results/shape/SmolLM2-135M-Instruct-sweep.json)|45850|`8012991a392312fcb5e526018d0ffb95a0be04f5b57d745b64d1ef04f3a82f04`|
|[results/shape/SmolLM2-135M-Instruct.json](results/shape/SmolLM2-135M-Instruct.json)|81158|`63210a03367c422dcf790ae2011bd9e951fd4a99cc6ff0fe24eb9c374471a87e`|
|[results/shape/fit.json](results/shape/fit.json)|47826|`a72b4c70cf9e99e8d29e8266ec27038651a184f7b6096b72a8ddef7a30a03eaa`|
|[results/shape/large.json](results/shape/large.json)|298480|`70df47fffee947ca728d48a5b580b127b6cd2e3b06144a9ba513c3f713e5a233`|
|[results/shape/natural.json](results/shape/natural.json)|338251|`ebe787ae1e12e4878ec59acc9a361e041732a874a885c0523893300c5937be54`|
|[results/shape/slim.json](results/shape/slim.json)|47827|`b2943ebd1f7c012cf38c84d5664140730a03036330f4f0149a4eb20c57218d81`|
|[results/shape/summary.json](results/shape/summary.json)|57702|`e7ec6156b788fde2cc8109ed23042f740b07150f0ef289f11bb794d6616e9b2e`|
|[results/shape/weights.sha256](results/shape/weights.sha256)|650|`b7e4930426c38e190373171ec6d10930d11f731f8a7c90cc0507494bf53a9c42`|

## results/slots

|文件|字节|SHA-256|
|---|---:|---|
|[results/slots/clients.json](results/slots/clients.json)|1128833|`9848358d0250a03b3050a049b59bc7de9add30a137335d4b792cdba204588d71`|
|[results/slots/environment.json](results/slots/environment.json)|722|`32ddd848b93fdf033ea9be44de172e597581130433830dbdd8745bbb1cca18f8`|
|[results/slots/fresh.json](results/slots/fresh.json)|1162550|`e0c92c218a82bc0d46fdd3c7950c68ec02bb92bfff3860e16dde88b089046846`|
|[results/slots/inputs.json](results/slots/inputs.json)|5509|`c73bcc457c113acc87390480571b58bda330dfc8a84034f9cd2abb91e1c28243`|
|[results/slots/summary.json](results/slots/summary.json)|10421|`acd51fd3ae3f5ee84cc6d8ab1baecf63a115e31fbf374dcdcbace9b078e23e47`|
|[results/slots/sweep.json](results/slots/sweep.json)|364051|`fb82b77961e7b167f11dde0892f90e0d51868fbefc9530f3ff6d8d6e9e80dcba`|
|[results/slots/weights.json](results/slots/weights.json)|963|`e53898b75b8140f2f0d9ba62e4e7017ca557ad8f4da271ae1f0c8a352704d7e6`|

## results/stability

|文件|字节|SHA-256|
|---|---:|---|
|[results/stability/adaptive.json](results/stability/adaptive.json)|334914|`8d3ac820a3e4cbf7ff4f3ec84fe6782398d55b678ba197655e347042ee6f5575`|
|[results/stability/adaptive_inv.json](results/stability/adaptive_inv.json)|40060|`42e51800563cda9009180e888bb320369192156ab5bbe3a785f85049a73f08f5`|
|[results/stability/summary.json](results/stability/summary.json)|14552|`99d12bc573740ffef7ffa453b0a0912bbd35ceea39dc76fcf39856fd206f1552`|

## results/state

|文件|字节|SHA-256|
|---|---:|---|
|[results/state/7b-bi.json](results/state/7b-bi.json)|49839|`e36f621e9a7492db65e12c09c21b31c0c9d2e09cede53ae23138a7a315766c7d`|
|[results/state/7b-cert.json](results/state/7b-cert.json)|186703|`b48f0f5b7635fc0d56cd2a3f9aa7e9ab76bc7eb1bc416b2306e634a06b8ee731`|
|[results/state/7b-share.json](results/state/7b-share.json)|106502|`cc499c4bed6ee5c66f3f18efd73c9d7b5a3ca723f5b39ca1c83abc7de1d7f8bf`|
|[results/state/7b-std.json](results/state/7b-std.json)|471403|`81bb0b8db798b5a1b4c4edd82d29770f13fea24032893a3256d42f7a7237536d`|
|[results/state/q05-bi.json](results/state/q05-bi.json)|48706|`cb812ce2fab338f610d3fa8a4bc3d04179dd96b5a447d438593e7f8a72700f27`|
|[results/state/q05-cert.json](results/state/q05-cert.json)|179953|`9808d894952c642b3718b05fbc366f3d0870499ca40fcabfde6cd3fd525b9bfd`|
|[results/state/q05-repeat.json](results/state/q05-repeat.json)|100860|`0c755746705516650c1e08a36819ee692fe58b9f72b9991c44d10ab8d45099b2`|
|[results/state/q05-share.json](results/state/q05-share.json)|100885|`0705e641066faa945159bcb5ad60dfe49dc5581e9ebd0882e1a7752d9c5ff5f6`|
|[results/state/q05-std.json](results/state/q05-std.json)|473639|`fb25514f9cfad7d8eb2cfe1765ae5b3749493f0840efe11b54520b4ca41ed965`|
|[results/state/smol-bi.json](results/state/smol-bi.json)|47666|`0371c0679076a042c16bfdcc30a650bb92024d81d861ba78aeb0f6356cf5d433`|
|[results/state/smol-cert.json](results/state/smol-cert.json)|186383|`481b8a6fb584e934a07317757eb9741ccd64054c13113b649789a93b3b1b07cf`|
|[results/state/smol-share.json](results/state/smol-share.json)|104283|`034902b6649504bac8b80f2ef14c7eb367773759233f9f17611edff019b3c737`|
|[results/state/smol-std.json](results/state/smol-std.json)|421952|`c01306ed8e7a9291f7a9236e364560f3c91354b6d18c74c4fdf76cd69ae06c06`|
|[results/state/summary.json](results/state/summary.json)|31818|`74c05fce538b8e5c1a7821135d60b97acb155f5b6b26e0f7f2b0a4e27c5e6d90`|

## results/turns

|文件|字节|SHA-256|
|---|---:|---|
|[results/turns/environment.json](results/turns/environment.json)|514|`0136e32093841c90f66f490d1c1360589e34b5ca46ff8051cd0ecbe8a362059c`|
|[results/turns/inputs.json](results/turns/inputs.json)|9762|`2210f22deebf91d2d50cac75a92b68a0e3f3784c2be71814381be1e64c66edf1`|
|[results/turns/service.json](results/turns/service.json)|1519649|`c3b6dbb5e54990dd966d1cdf2ed5002791e2ff0260e28ac7f63390b6c1cbbcec`|
|[results/turns/summary.json](results/turns/summary.json)|16130|`d5e703f9014bd57a4a5657352c331403e08157ca015a1ce82fde9dbdc431f858`|
|[results/turns/turns.json](results/turns/turns.json)|1225851|`b01cf11a0f8aa3c230bfac035b1ffdb306bbe41f6aa41925267c9c104c601520`|
|[results/turns/weights09.json](results/turns/weights09.json)|963|`e53898b75b8140f2f0d9ba62e4e7017ca557ad8f4da271ae1f0c8a352704d7e6`|

## root

|文件|字节|SHA-256|
|---|---:|---|
|[.gitattributes](.gitattributes)|132|`f7e572893c88c116e0c23a4c816868eb179f84a6cf00afc9d953d2446946c78f`|
|[.gitignore](.gitignore)|293|`0d45fc7c42212f537576c3f1a6e1ddd11645a7032f0e2ecdf86b9fc8bc303b5c`|
|[EXPERIMENTS.csv](EXPERIMENTS.csv)|44435|`59280ec272e7ee14893304057802942711e57684592ba526743709ee4100b772`|
|[README.md](README.md)|68785|`8c18b1e3f7dceb65119fda9326564d5fcbf9b8b1a74c2a2f9b67ab66a45f2ab4`|
|[REPRODUCE_RISK.md](REPRODUCE_RISK.md)|7005|`e354052bd49fdc78b921f966bd1b0365ed4c3e125f642e603f32a651f7fa401d`|
|[REPRODUCE_SHAPE.md](REPRODUCE_SHAPE.md)|6676|`1338b06e45e5ce8a9e0a98c49c4e7db8dc109ac16cddab864a41337782268e55`|
|[RESEARCH_LEDGER.md](RESEARCH_LEDGER.md)|22329|`d0a885d4aa116329d954af1c40cc32fe8e55af9c3eb2b42aa63efcbadf82e624`|
|[RESEARCH_REVIEW.md](RESEARCH_REVIEW.md)|9003|`9b2352dc6decc55f7177d1625850c4fa82fca465323b866f587d67c766679e0b`|
|[RESEARCH_REVIEW.pdf](RESEARCH_REVIEW.pdf)|340982|`44468ca98f5f05051b83f94f6c64282ca6b81f5d8b7979743472907bbe39371d`|
|[RISK_TABLES.md](RISK_TABLES.md)|47274|`ddcbd3180b96735ab9a0ad70242f2b6c76cee275c9ab84335bf298b4de3162e0`|
|[requirements-gpu.txt](requirements-gpu.txt)|159|`058eedf11e2f584c9f74cc5dfd8a6b6cc084b6abc252fe37f80e9ed72e4b12f0`|
|[requirements.txt](requirements.txt)|132|`fe142b5ea7e605f0f7622138cae975cb78025f7cc7e6894f230a661d18a3bbc1`|

## tests

|文件|字节|SHA-256|
|---|---:|---|
|[tests/test_ablation21.py](tests/test_ablation21.py)|1580|`23ecbb44dd9144be789d2016c72c2aa1e13da06e85ffa87eb5bb9b3cef8b5c87`|
|[tests/test_cache_ablation.py](tests/test_cache_ablation.py)|4814|`54d46053102c94c38d1b27c0a2a7d17e79f76b5b7f01e6e286bf18f866c9bdfd`|
|[tests/test_decision.py](tests/test_decision.py)|1789|`6397d08f4ea4ec4ae1c52a4600b467387c90baab1fa28ef0d58fcf187b5c692a`|
|[tests/test_dispatch.py](tests/test_dispatch.py)|3660|`dc3134d1e0aecfbe1fb1a3ab25fbe8c32fbf9fe5d2ab4398c1bc798adc3b00e1`|
|[tests/test_engine.py](tests/test_engine.py)|2525|`87fd99eff3f9c5d33860ea946a042e803d1f59d0aeabfe251972beaf0da8970b`|
|[tests/test_frontier.py](tests/test_frontier.py)|1639|`c313e2fe2962e97d16f5b7fd518b432451bde278c094e82b11f062e2d1712f2a`|
|[tests/test_frontier20.py](tests/test_frontier20.py)|1557|`35ed167bbf20e1d2000bc900647ba2d9432ec75b1c6b432711e9fc34ebde24fb`|
|[tests/test_guard.py](tests/test_guard.py)|3117|`f0b05b026198869f0f5ce809cd7c20371e6d0b9687a662b84e154c7c7353c473`|
|[tests/test_kv_operator.py](tests/test_kv_operator.py)|2545|`a86881b71d8ca2ec963191dd5d3909317ff5d48f974b7dd3b391d0eaf18f3282`|
|[tests/test_kv_probe.py](tests/test_kv_probe.py)|2108|`9a25ce0da81217bebd62fa0fddb1a532d237f1091b73197f4f911bfd66f6887d`|
|[tests/test_labs.py](tests/test_labs.py)|7437|`3200509461fa42c333eff67de590e7f23cd3891e03aff597741cce9915499405`|
|[tests/test_lt.py](tests/test_lt.py)|4024|`4f5e5a96384d6c34b7209f824314f0df06b8700dd4c7db1e4096a9891c92ff0e`|
|[tests/test_online.py](tests/test_online.py)|1739|`2429c5f51b49a2f12a03bce1209a1ae3921488920299fc9418704296125e92f3`|
|[tests/test_placement.py](tests/test_placement.py)|3064|`8f853718cb0d3521b54df9f195c219b79ce52db9c8dd0cc0e0251c4df62d976a`|
|[tests/test_probes.py](tests/test_probes.py)|2402|`214227379af2e238b43d983e3c0bf5b68187c33ebbab3ae672a8eb878f26f5a6`|
|[tests/test_report.py](tests/test_report.py)|1386|`f61d5db5cfd283d7f25eb97b9c544dfa9218a25398bfc5d0af8e32f4d538bebb`|
|[tests/test_risk.py](tests/test_risk.py)|2612|`d7654445e56e3e03208e1d5069413669447bc2f0d4c2bde1ad1bbf8487e8e4a1`|
|[tests/test_rowtest.py](tests/test_rowtest.py)|1687|`1e0e35ee18e83a305d93b1f43ad08411f07e113401f6e1f115c99eb7af2fee7f`|
|[tests/test_scale.py](tests/test_scale.py)|2782|`febfb29a1b00d3d95e10bc96dbc7442397b35f6391971caa163212e095a0980b`|
|[tests/test_shape.py](tests/test_shape.py)|5290|`223a6c493ca38687d2a723d0bc31b6efad1b670d1e4eb2bb2766a7907fbe275e`|
|[tests/test_slots.py](tests/test_slots.py)|3040|`7430ab729a80e3447f0e594a37c5dcbd3b8033aa0a281d43438d0973044e86d8`|
|[tests/test_stability.py](tests/test_stability.py)|3262|`64f3830de55ea14cc4cd35f4b8aeb0b34b38c8cd73686d367cccc3dc5339b0fb`|
|[tests/test_state.py](tests/test_state.py)|2644|`a76c958cfbbce151c22cfebfe2727d342f292dfc0dbb55e5af42258fd9c48b0f`|
|[tests/test_transfer22.py](tests/test_transfer22.py)|1254|`42fbcbecf7e7993a3cc0203af21d818aca9210a6d372d1933bf717825048a6c5`|
|[tests/test_turns.py](tests/test_turns.py)|2831|`0ed8d6821803270ea18c46e7b66dd974b486b1d451ceac06ac9425f2eae13a5d`|

## tools

|文件|字节|SHA-256|
|---|---:|---|
|[tools/decision_report.py](tools/decision_report.py)|19524|`a4863b707cee072f57f7914239779a62ff0a7ff79ab91dd371f7e9f55ed3b078`|
|[tools/engine_report.py](tools/engine_report.py)|23955|`afee49208af47bd63e47f214265fd4b68210891da7b0dd2b565b37204ec92834`|
|[tools/evidence_report.py](tools/evidence_report.py)|8209|`1f847ef0d7d440f393569af890e162cb8adc4ed0f4d829b72ab34d23d66537d2`|
|[tools/kv_history.py](tools/kv_history.py)|34412|`ad0167877b64e0b46796633794bf599cebe2105a9c26ff0adbb2469ee1306b9e`|
|[tools/kv_operator_report.py](tools/kv_operator_report.py)|17909|`0995c9e64d13a532aa89c15a209db79fbf8789b2136dbcabc8d6a42228d47382`|
|[tools/lt_grade22.py](tools/lt_grade22.py)|2341|`bf17892fc0a8f7b453ef3613a53734df864283e0e3794516f45ab0bb175a5a1f`|
|[tools/lt_inventory.py](tools/lt_inventory.py)|2601|`8aa847b5600376847ac20f17f30d61b673762e3bdd77da928108427bc292d1d4`|
|[tools/lt_report.py](tools/lt_report.py)|59262|`15143a9c9a902764f43ffd208f1f404d222c8d9c112aebddc10ff1fe2fc663a6`|
|[tools/lt_review22.py](tools/lt_review22.py)|3942|`8f40d6e12db092f6051de58c268bab1c965fbff78a439e6a8484a8b2c703829d`|
|[tools/online_report.py](tools/online_report.py)|12032|`98aebf1b47c87185de674a77c475391149f8332b6dc2a99d730a95c57b642b9f`|
|[tools/research_report.py](tools/research_report.py)|40756|`b8e354708694a67b5350c8d70c9f544c774f0a869726edab308e6b78f0a6bca1`|
|[tools/risk_report.py](tools/risk_report.py)|13701|`0a91404c3c151babf8dd08df07f71a53d88bb74c0a132c2488b72ab8220aad03`|
|[tools/risk_tables.py](tools/risk_tables.py)|5425|`15b017b60bfa1b57c45f58119f84e85d3afd14c97574b92b0699dca68c9c694d`|
|[tools/selective_report.py](tools/selective_report.py)|44368|`c816e92c68507e72460e5fddf13b4103ae1cbe9a5c8776dcb9291a37b2afab7e`|
|[tools/shape_common.py](tools/shape_common.py)|1248|`1e788f7e6acb6eabc8588522c8e9ed3c2070cce162de03646315ae5c51a8bf31`|
|[tools/stability_report.py](tools/stability_report.py)|10669|`192f5aa61c0d3170612a1fd68ce0fb7f3b826129179d9ec6482e1c6c42ab1327`|
|[tools/state_report.py](tools/state_report.py)|20494|`b24f07bdedbaabc0592d63bf86aa1e609aa8aeee2b01788658c0d9773044cc7c`|
