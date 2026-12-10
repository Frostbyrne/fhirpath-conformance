# Sources of the test suite

All files under `suite/fhir-test-cases/` are verbatim copies from [FHIR/fhir-test-cases](https://github.com/FHIR/fhir-test-cases),
commit `bde5d07950c72143c025919be776c4b2938649f4` (committed 2026-12-10T03:08:46Z), fetched 2026-12-10 from
`https://raw.githubusercontent.com/FHIR/fhir-test-cases/bde5d07950c72143c025919be776c4b2938649f4/<path>`.

Licence: Apache-2.0 (`LICENSE.txt`, from the same commit). The example resources are FHIR specification examples (CC0).

Why fhir-test-cases and not HL7/FHIRPath: HL7/FHIRPath `tests/README.md` (master, commit `0e05192d78266c6f4cf1dee7bd27414cf8143133`)
says the tests are now maintained in fhir-test-cases, and the header of `r5/fhirpath/tests-fhir-r5.xml` names the R5 file there
as the source of truth, with the R4 file and the HL7/FHIRPath copies maintained "for reference and distribution only".
Both the R4 and the R5 files are used: they differ (R4 1711 tests, R5 1874 tests after the exclusions below; the R5 file has R5-only
groups and inputs, e.g. ccda.xml, HTML checks, terminology tests).

Excluded on purpose: the `hacker` group in each file (wrapped in `<hacker>` so that tests/group/test readers skip it; its
expressions are built to exhaust memory or never finish). Not fetched: `tests-fhir-*-warnings.xml` (static type warnings
that only the Java reference engine reports).

| path | bytes | sha256 |
|---|---:|---|
| `LICENSE.txt` | 11357 | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |
| `r4/appointment-examplereq.json` | 2222 | `0bc59eff908363c1183932e15738e288e1fb7dabb643dcdea6cf62e1d9478864` |
| `r4/bundle-document-ips.json` | 13451 | `8339f2e3de62f81a14c3b8036df7ddc7378c4e6d1e11c81f049db134c6648e83` |
| `r4/bundle-document-sections.json` | 5792 | `899a9bf0d86143454a382a078ed39d05948eee53c0108bfc416c70a24b2a578d` |
| `r4/codesystem-example.xml` | 2460 | `da56c88f1e329359b9e7eb376c84ddcd70abe97f0f932ee8a7b8b20cb55e8363` |
| `r4/explanationofbenefit-example.json` | 785 | `fb6cdaca18a18e2c2b26e93cbe16709c0ff5ca9a15b7725531fa576d5034f899` |
| `r4/fhirpath/tests-fhir-r4.xml` | 611203 | `3d2feb5d986ab6a88121450fcaf77b63ffa9d592f4c291341ace507940a5a3dd` |
| `r4/observation-example.xml` | 3872 | `80a32392067c65612f0fbffcd94e3832d5f21c356cf1ff7a61ded1c8032ff360` |
| `r4/parameters-example-decimals.xml` | 610 | `bbc2db206494abc5abf29a7e7760ba70602d124009be2d992df88cb056078b48` |
| `r4/parameters-example-large-exponents.xml` | 1193 | `fc27e8c77a55cced29196e4e6e22ee386ccb1e26c8c34cbb61a9c352ff06f892` |
| `r4/parameters-example-quantities.xml` | 865 | `6b046a8a23a9b96b70a8d18a98382c7b2d05b7f72f076c2c3e82527b60692fd2` |
| `r4/parameters-example-types.xml` | 659 | `38dc7daa23a7bc6117b59008a47daa737a9e031ecdccf01d9190e5697d62baff` |
| `r4/parameters-quantity-unit-text.xml` | 562 | `837a174a2bd809213a89396fd3e5a981143e1a6e217aaf97fef50ea47900766c` |
| `r4/patient-container-example.json` | 276 | `cec75206b31d2090285908050ab8c8bd11237008bcc36d8a6e6326b9ced4b884` |
| `r4/patient-equality.json` | 1566 | `145f6a48dac77f99ef96c64d82fc287b9772684bbc3b5153d3a5b6dfc890b455` |
| `r4/patient-example-period.xml` | 3913 | `3d02211271484cf069fb4c2ca72ad27a9179b24e60d7b3d292825ff097bd27cd` |
| `r4/patient-example.xml` | 3874 | `606695d227a8669dc6ef2669957b1684990b2e127a82592008642c50359324fd` |
| `r4/patient-name-extensions.json` | 458 | `25d3b1fa540fc4586bee49d5b56106a967d6339461a802fb5e0fa5bb8469b827` |
| `r4/questionnaire-example.xml` | 4129 | `06e56aa1ab4c206fad6159f5fa8321b7d8a7666ce682ac5be128ff5ac6113048` |
| `r4/valueset-example-expansion.xml` | 6873 | `2fd28a9377eedfe9c0ff17a5d1756c40bc88b393a889853b75b883283a75919d` |
| `r5/appointment-examplereq.json` | 2252 | `7134d442ded22067c13684a3d628fb94aea8eb3c3e768d23c6e7b48a77ad5aff` |
| `r5/bundle-document-ips.json` | 13558 | `b16a06f623d077a95771c24824a35237520fb37aaced434ac6f1eaaa5f1e2c5f` |
| `r5/bundle-document-sections.json` | 5818 | `dabe2b78bb8c98a2d1def9f696dfe25c2080953a9572b08f5f879b171a758802` |
| `r5/bundle-html-p-nesting.xml` | 1302 | `495bf9b5ec663325fadda870328add1dba9f128a76cc7b8c14cfaafcb4cb124d` |
| `r5/ccda.xml` | 31023 | `b22562523e88305178ced0b8c6f7b3d04f94c84de8202046d3287063b5eb1629` |
| `r5/codesystem-example.xml` | 2460 | `da56c88f1e329359b9e7eb376c84ddcd70abe97f0f932ee8a7b8b20cb55e8363` |
| `r5/conceptmap-example.xml` | 4510 | `ae32441980c2d2e3e88fb63589f08cf3f3fe9fe7b99ee07fe73a87d0b54e1b2d` |
| `r5/diagnosticreport-eric.json` | 4232 | `32d6c908765127486047326c4abc978ae198d7da780e3483e2b05eaca3c87ca5` |
| `r5/explanationofbenefit-example.json` | 785 | `fb6cdaca18a18e2c2b26e93cbe16709c0ff5ca9a15b7725531fa576d5034f899` |
| `r5/fhirpath/testSchema.xsd` | 14094 | `585bd6264158e0605fbd8e8ac0980e407b8e78b124c24b9f8ab3242a4c2ce227` |
| `r5/fhirpath/tests-fhir-r5.xml` | 672922 | `d2b7852d52a68f1d51fb0f5b4ab22b9d3dad7f2259e7f2445f3022d5d2290d1d` |
| `r5/observation-example.xml` | 3874 | `8335e52062b414b4577e3ec56d5a188a8ec58afa9070019493ae4de6357ffa66` |
| `r5/parameters-example-decimals.xml` | 610 | `bbc2db206494abc5abf29a7e7760ba70602d124009be2d992df88cb056078b48` |
| `r5/parameters-example-html.xml` | 679 | `ac7cd709d7606628e663112ae295bc5ba0fff1fc09819eaf0cd9a538459fcf03` |
| `r5/parameters-example-large-exponents.xml` | 1193 | `fc27e8c77a55cced29196e4e6e22ee386ccb1e26c8c34cbb61a9c352ff06f892` |
| `r5/parameters-example-quantities.xml` | 865 | `6b046a8a23a9b96b70a8d18a98382c7b2d05b7f72f076c2c3e82527b60692fd2` |
| `r5/parameters-example-types.xml` | 574 | `72c630f9b38dece1f6439771001f8368d9a0fa018852e37afaeed5010ebce553` |
| `r5/parameters-quantity-unit-text.xml` | 562 | `837a174a2bd809213a89396fd3e5a981143e1a6e217aaf97fef50ea47900766c` |
| `r5/patient-container-example.json` | 276 | `cec75206b31d2090285908050ab8c8bd11237008bcc36d8a6e6326b9ced4b884` |
| `r5/patient-equality.json` | 1566 | `145f6a48dac77f99ef96c64d82fc287b9772684bbc3b5153d3a5b6dfc890b455` |
| `r5/patient-example-name.xml` | 3909 | `792db7d9bef432fdea5e30089812486a1efc34206c88cb76933bc63f4ea08c0e` |
| `r5/patient-example-period.xml` | 3913 | `3d02211271484cf069fb4c2ca72ad27a9179b24e60d7b3d292825ff097bd27cd` |
| `r5/patient-example.xml` | 3874 | `606695d227a8669dc6ef2669957b1684990b2e127a82592008642c50359324fd` |
| `r5/patient-name-extensions.json` | 458 | `25d3b1fa540fc4586bee49d5b56106a967d6339461a802fb5e0fa5bb8469b827` |
| `r5/questionnaire-example.xml` | 4129 | `2394428e574905eceaf7f580c0b2faf1c3bf5cdac42fdabc99e3b266065709a6` |
| `r5/valueset-example-expansion.xml` | 6873 | `2fd28a9377eedfe9c0ff17a5d1756c40bc88b393a889853b75b883283a75919d` |

## Stable subset (`stable-r4.txt`, `stable-r5.txt`)

Names of the tests that were in the suite at fhir-test-cases commit `f3c460b15e4e8509c1eeb3eda7d3f5032824b399`
(2026-09-17) with the same expression, `invalid` attribute, input file and outputs as at the pinned commit above:
r4 936 of 1711, r5 1063 of 1874. From October to December 2026 the suite file had dozens of commits adding tests,
many of them alongside fixes in org.hl7.fhir.core, so `score.py` also reports each engine's pass rate on this older,
unchanged subset. The 2026-09-17 files were fetched from
`https://raw.githubusercontent.com/FHIR/fhir-test-cases/f3c460b15e4e8509c1eeb3eda7d3f5032824b399/<suite>/fhirpath/tests-fhir-<suite>.xml`
only to compute these lists; they are not stored here.
