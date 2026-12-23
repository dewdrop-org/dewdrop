// Generated from multi-machine Wave C33 benchmark runs (131 cases, 16 suites; 7 languages on x86-64: Dewdrop, Dewdrop C, C, Rust, Zig, Goose, Faun; 3 languages on M1 and RISC-V 64).

export type BenchLang = 'dew' | 'dew_cc' | 'c' | 'rust' | 'zig' | 'goose' | 'faun';
export type BenchScope = 'all' | 'idiomatic' | 'optimized';
export type BenchArch = 'x86_64' | 'aarch64' | 'riscv64';

export interface BenchCase {
  name: string;
  variant: 'idiomatic' | 'optimized' | 'stdlib';
  ns: Record<BenchLang, number | null>;
  ratios: Record<BenchLang, number | null>;
}

export interface BenchSuite {
  id: string;
  name: string;
  cases: BenchCase[];
  geomean: Record<BenchScope, Record<BenchLang, number | null> | null>;
  buildMs: Record<BenchLang, number | null>;
  binKiB: Record<BenchLang, number | null>;
}

export interface SelfHostStat {
  target: string;
  time: string;
  rss: string;
}

export interface BenchmarkDataset {
  cpu: string;
  resultsFile?: string;
  totalCases: number;
  idiomaticCases: number;
  optimizedCases: number;
  summary: Record<BenchScope, Record<BenchLang, number | null>>;
  buildSummary: {
    medianCompileMs: Record<BenchLang, number | null>;
    medianBinKiB: Record<BenchLang, number | null>;
    peakRssMiB?: Record<BenchLang, number | null>;
    selfHost: SelfHostStat[];
  };
  suites: BenchSuite[];
}

// Generated from Wave C33 x86-64 results + 7-language corpus (131 cases, 16 suites, Ryzen 7 8845HS CPU 4).
export const BENCHMARKS: BenchmarkDataset = {
  "cpu": "Ryzen 7 8845HS (Linux x86-64)",
  "resultsFile": "RESULTS.md",
  "totalCases": 131,
  "idiomaticCases": 67,
  "optimizedCases": 64,
  "summary": {
    "all": {
      "dew": 0.9752,
      "dew_cc": 1.0348,
      "c": 1.0,
      "rust": 1.0506,
      "zig": 1.1045,
      "goose": 1.2793,
      "faun": 2.271
    },
    "idiomatic": {
      "dew": 0.9193,
      "dew_cc": 0.8863,
      "c": 1.0,
      "rust": 1.0794,
      "zig": 1.1954,
      "goose": 1.0933,
      "faun": 2.1143
    },
    "optimized": {
      "dew": 1.0373,
      "dew_cc": 1.2171,
      "c": 1.0,
      "rust": 1.0214,
      "zig": 1.0167,
      "goose": 1.508,
      "faun": 2.4476
    }
  },
  "buildSummary": {
    "medianCompileMs": {
      "dew": 19.9,
      "dew_cc": 28.2,
      "c": 384.2,
      "rust": 2242.9,
      "zig": 798.7,
      "goose": 615.3,
      "faun": 215.1
    },
    "medianBinKiB": {
      "dew": 228.3,
      "dew_cc": 120.2,
      "c": 35.7,
      "rust": 1983.6,
      "zig": 1204.7,
      "goose": 101.5,
      "faun": 70.4
    },
    "selfHost": [
      {
        "target": "x86_64 rel",
        "time": "1701.8 ms",
        "rss": "27.3 MiB"
      },
      {
        "target": "x86_64 dbg",
        "time": "500.0 ms",
        "rss": "19.3 MiB"
      },
      {
        "target": "aarch64",
        "time": "985.4 ms",
        "rss": "22.0 MiB"
      },
      {
        "target": "riscv64",
        "time": "1032.5 ms",
        "rss": "21.4 MiB"
      },
      {
        "target": "wasm32",
        "time": "999.7 ms",
        "rss": "18.4 MiB"
      }
    ],
    "peakRssMiB": {
      "dew": 8.3,
      "dew_cc": 8.5,
      "c": 140.1,
      "rust": 192.4,
      "zig": 152.6,
      "goose": 74.2,
      "faun": null
    }
  },
  "suites": [
    {
      "id": "01_float_sci",
      "name": "Float & Sci",
      "cases": [
        {
          "name": "nbody",
          "variant": "idiomatic",
          "ns": {
            "dew": 2563450,
            "dew_cc": 2404856,
            "c": 1576742,
            "rust": 1934045,
            "zig": 1407866,
            "goose": 2382910,
            "faun": 2582137
          },
          "ratios": {
            "dew": 1.6258,
            "dew_cc": 1.5252,
            "c": 1.0,
            "rust": 1.2302,
            "zig": 0.8955,
            "goose": 1.5157,
            "faun": 1.6425
          }
        },
        {
          "name": "nbody",
          "variant": "optimized",
          "ns": {
            "dew": 1083048,
            "dew_cc": 2290082,
            "c": 1032890,
            "rust": 1039482,
            "zig": 1063669,
            "goose": 2254958,
            "faun": 2194234
          },
          "ratios": {
            "dew": 1.0486,
            "dew_cc": 2.2172,
            "c": 1.0,
            "rust": 0.9868,
            "zig": 1.0097,
            "goose": 2.1406,
            "faun": 2.083
          }
        },
        {
          "name": "mandelbrot",
          "variant": "idiomatic",
          "ns": {
            "dew": 2266129,
            "dew_cc": 2265835,
            "c": 8025560,
            "rust": 9473298,
            "zig": 9441698,
            "goose": 8919839,
            "faun": 8709573
          },
          "ratios": {
            "dew": 0.2824,
            "dew_cc": 0.2823,
            "c": 1.0,
            "rust": 1.1807,
            "zig": 1.1768,
            "goose": 1.1117,
            "faun": 1.0855
          }
        },
        {
          "name": "mandelbrot",
          "variant": "optimized",
          "ns": {
            "dew": 315093,
            "dew_cc": 355183,
            "c": 301441,
            "rust": 327389,
            "zig": 355633,
            "goose": 976343,
            "faun": 556387
          },
          "ratios": {
            "dew": 1.0453,
            "dew_cc": 1.1783,
            "c": 1.0,
            "rust": 1.0863,
            "zig": 1.18,
            "goose": 3.2395,
            "faun": 1.8461
          }
        },
        {
          "name": "matmul",
          "variant": "idiomatic",
          "ns": {
            "dew": 193800,
            "dew_cc": 195802,
            "c": 1504383,
            "rust": 1469278,
            "zig": 1492884,
            "goose": 1514598,
            "faun": 1989778
          },
          "ratios": {
            "dew": 0.1288,
            "dew_cc": 0.1302,
            "c": 1.0,
            "rust": 0.9906,
            "zig": 1.0065,
            "goose": 1.0212,
            "faun": 1.3415
          }
        },
        {
          "name": "matmul",
          "variant": "optimized",
          "ns": {
            "dew": 67006,
            "dew_cc": 78718,
            "c": 67151,
            "rust": 72485,
            "zig": 69230,
            "goose": 265493,
            "faun": 354349
          },
          "ratios": {
            "dew": 0.9978,
            "dew_cc": 1.1723,
            "c": 1.0,
            "rust": 1.0787,
            "zig": 1.0303,
            "goose": 3.9511,
            "faun": 5.2735
          }
        },
        {
          "name": "spectral_norm",
          "variant": "idiomatic",
          "ns": {
            "dew": 2215956,
            "dew_cc": 2257698,
            "c": 6179375,
            "rust": 6285003,
            "zig": 6332682,
            "goose": 6567423,
            "faun": 6564808
          },
          "ratios": {
            "dew": 0.3586,
            "dew_cc": 0.3654,
            "c": 1.0,
            "rust": 1.0182,
            "zig": 1.0259,
            "goose": 1.064,
            "faun": 1.0635
          }
        },
        {
          "name": "spectral_norm",
          "variant": "optimized",
          "ns": {
            "dew": 1570537,
            "dew_cc": 1544838,
            "c": 1518379,
            "rust": 1517086,
            "zig": 1517872,
            "goose": 3181286,
            "faun": 2210968
          },
          "ratios": {
            "dew": 1.0344,
            "dew_cc": 1.0174,
            "c": 1.0,
            "rust": 1.0003,
            "zig": 1.0008,
            "goose": 2.0976,
            "faun": 1.4578
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "idiomatic",
          "ns": {
            "dew": 523168,
            "dew_cc": 611270,
            "c": 475525,
            "rust": 519675,
            "zig": 527567,
            "goose": 624770,
            "faun": 720309
          },
          "ratios": {
            "dew": 1.1002,
            "dew_cc": 1.2855,
            "c": 1.0,
            "rust": 1.0945,
            "zig": 1.1111,
            "goose": 1.3158,
            "faun": 1.517
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "optimized",
          "ns": {
            "dew": 129167,
            "dew_cc": 175210,
            "c": 139202,
            "rust": 128085,
            "zig": 125694,
            "goose": 332692,
            "faun": 352171
          },
          "ratios": {
            "dew": 0.9279,
            "dew_cc": 1.2587,
            "c": 1.0,
            "rust": 0.9225,
            "zig": 0.9052,
            "goose": 2.396,
            "faun": 2.5363
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6901,
          "dew_cc": 0.7969,
          "c": 1.0,
          "rust": 1.0552,
          "zig": 1.03,
          "goose": 1.7868,
          "faun": 1.7625
        },
        "idiomatic": {
          "dew": 0.4716,
          "dew_cc": 0.4832,
          "c": 1.0,
          "rust": 1.099,
          "zig": 1.0387,
          "goose": 1.1923,
          "faun": 1.3101
        },
        "optimized": {
          "dew": 1.0098,
          "dew_cc": 1.3143,
          "c": 1.0,
          "rust": 1.0131,
          "zig": 1.0215,
          "goose": 2.6779,
          "faun": 2.3713
        }
      },
      "buildMs": {
        "dew": 18.0,
        "dew_cc": 45.1,
        "c": 407.8,
        "rust": 2302.3,
        "zig": 806.2,
        "goose": 557.7,
        "faun": 296.1
      },
      "binKiB": {
        "dew": 230.3,
        "dew_cc": 139.6,
        "c": 41.2,
        "rust": 1998.7,
        "zig": 1219.1,
        "goose": 111.6,
        "faun": 65.0
      }
    },
    {
      "id": "02_int_crypto",
      "name": "Int & Crypto",
      "cases": [
        {
          "name": "sieve",
          "variant": "idiomatic",
          "ns": {
            "dew": 606881,
            "dew_cc": 492321,
            "c": 694293,
            "rust": 1095704,
            "zig": 1583903,
            "goose": 1100609,
            "faun": 1948639
          },
          "ratios": {
            "dew": 0.8741,
            "dew_cc": 0.7091,
            "c": 1.0,
            "rust": 1.5656,
            "zig": 2.2631,
            "goose": 1.5726,
            "faun": 2.7843
          }
        },
        {
          "name": "sieve",
          "variant": "optimized",
          "ns": {
            "dew": 149564,
            "dew_cc": 161272,
            "c": 136828,
            "rust": 138281,
            "zig": 136920,
            "goose": 264803,
            "faun": 337372
          },
          "ratios": {
            "dew": 1.0931,
            "dew_cc": 1.1786,
            "c": 1.0,
            "rust": 1.0055,
            "zig": 0.9956,
            "goose": 1.9254,
            "faun": 2.4531
          }
        },
        {
          "name": "sha256",
          "variant": "idiomatic",
          "ns": {
            "dew": 738105,
            "dew_cc": 865167,
            "c": 714536,
            "rust": 733691,
            "zig": 697533,
            "goose": 666957,
            "faun": 930500
          },
          "ratios": {
            "dew": 1.033,
            "dew_cc": 1.2108,
            "c": 1.0,
            "rust": 1.0223,
            "zig": 0.972,
            "goose": 0.9294,
            "faun": 1.2966
          }
        },
        {
          "name": "sha256",
          "variant": "optimized",
          "ns": {
            "dew": 632383,
            "dew_cc": 1228613,
            "c": 622378,
            "rust": 643447,
            "zig": 595879,
            "goose": 639349,
            "faun": 820151
          },
          "ratios": {
            "dew": 1.0161,
            "dew_cc": 1.9741,
            "c": 1.0,
            "rust": 1.0316,
            "zig": 0.9553,
            "goose": 1.025,
            "faun": 1.3149
          }
        },
        {
          "name": "chacha20",
          "variant": "idiomatic",
          "ns": {
            "dew": 1546199,
            "dew_cc": 1452111,
            "c": 1241346,
            "rust": 1234331,
            "zig": 1198419,
            "goose": 1540148,
            "faun": 3308836
          },
          "ratios": {
            "dew": 1.2456,
            "dew_cc": 1.1698,
            "c": 1.0,
            "rust": 0.9915,
            "zig": 0.9627,
            "goose": 1.2372,
            "faun": 2.658
          }
        },
        {
          "name": "chacha20",
          "variant": "optimized",
          "ns": {
            "dew": 295059,
            "dew_cc": 297940,
            "c": 250471,
            "rust": 255863,
            "zig": 250535,
            "goose": 532036,
            "faun": 1355386
          },
          "ratios": {
            "dew": 1.178,
            "dew_cc": 1.1895,
            "c": 1.0,
            "rust": 1.0102,
            "zig": 0.9891,
            "goose": 2.1005,
            "faun": 5.3512
          }
        },
        {
          "name": "fft",
          "variant": "idiomatic",
          "ns": {
            "dew": 131456,
            "dew_cc": 133282,
            "c": 128552,
            "rust": 131802,
            "zig": 139084,
            "goose": 124299,
            "faun": 208099
          },
          "ratios": {
            "dew": 1.0226,
            "dew_cc": 1.0368,
            "c": 1.0,
            "rust": 0.9915,
            "zig": 1.0462,
            "goose": 0.935,
            "faun": 1.5654
          }
        },
        {
          "name": "fft",
          "variant": "optimized",
          "ns": {
            "dew": 59685,
            "dew_cc": 57978,
            "c": 55273,
            "rust": 50213,
            "zig": 62238,
            "goose": 90474,
            "faun": 113874
          },
          "ratios": {
            "dew": 1.0798,
            "dew_cc": 1.0489,
            "c": 1.0,
            "rust": 0.8793,
            "zig": 1.0899,
            "goose": 1.5844,
            "faun": 1.9942
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0626,
          "dew_cc": 1.1483,
          "c": 1.0,
          "rust": 1.0475,
          "zig": 1.108,
          "goose": 1.3511,
          "faun": 2.1837
        },
        "idiomatic": {
          "dew": 1.0356,
          "dew_cc": 1.0102,
          "c": 1.0,
          "rust": 1.12,
          "zig": 1.22,
          "goose": 1.1403,
          "faun": 1.9687
        },
        "optimized": {
          "dew": 1.0902,
          "dew_cc": 1.3053,
          "c": 1.0,
          "rust": 0.9797,
          "zig": 1.0063,
          "goose": 1.6009,
          "faun": 2.4222
        }
      },
      "buildMs": {
        "dew": 17.0,
        "dew_cc": 39.5,
        "c": 450.1,
        "rust": 2255.3,
        "zig": 734.9,
        "goose": 538.6,
        "faun": 320.9
      },
      "binKiB": {
        "dew": 206.3,
        "dew_cc": 128.0,
        "c": 33.3,
        "rust": 1971.8,
        "zig": 1191.0,
        "goose": 99.4,
        "faun": 76.9
      }
    },
    {
      "id": "03_parsing_codecs",
      "name": "Parsing & Codecs",
      "cases": [
        {
          "name": "json_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 108437,
            "dew_cc": 108777,
            "c": 117315,
            "rust": 58517,
            "zig": 66918,
            "goose": 68042,
            "faun": 147402
          },
          "ratios": {
            "dew": 0.9243,
            "dew_cc": 0.9272,
            "c": 1.0,
            "rust": 0.5029,
            "zig": 0.5751,
            "goose": 0.5848,
            "faun": 1.2669
          }
        },
        {
          "name": "json_parse",
          "variant": "optimized",
          "ns": {
            "dew": 78250,
            "dew_cc": 64686,
            "c": 54201,
            "rust": 51755,
            "zig": 50492,
            "goose": 58915,
            "faun": 100477
          },
          "ratios": {
            "dew": 1.4437,
            "dew_cc": 1.1934,
            "c": 1.0,
            "rust": 0.959,
            "zig": 0.9356,
            "goose": 1.0916,
            "faun": 1.8617
          }
        },
        {
          "name": "csv_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 366963,
            "dew_cc": 432051,
            "c": 400773,
            "rust": 480589,
            "zig": 432422,
            "goose": 382774,
            "faun": 695069
          },
          "ratios": {
            "dew": 0.9156,
            "dew_cc": 1.078,
            "c": 1.0,
            "rust": 1.2226,
            "zig": 1.1,
            "goose": 0.9737,
            "faun": 1.7682
          }
        },
        {
          "name": "csv_parse",
          "variant": "optimized",
          "ns": {
            "dew": 248562,
            "dew_cc": 214998,
            "c": 217645,
            "rust": 211192,
            "zig": 265018,
            "goose": 363762,
            "faun": 463209
          },
          "ratios": {
            "dew": 1.1421,
            "dew_cc": 0.9878,
            "c": 1.0,
            "rust": 0.971,
            "zig": 1.2184,
            "goose": 1.6724,
            "faun": 2.1296
          }
        },
        {
          "name": "base64",
          "variant": "idiomatic",
          "ns": {
            "dew": 280228,
            "dew_cc": 129257,
            "c": 218825,
            "rust": 272791,
            "zig": 215252,
            "goose": 247295,
            "faun": 452139
          },
          "ratios": {
            "dew": 1.2806,
            "dew_cc": 0.5907,
            "c": 1.0,
            "rust": 1.2476,
            "zig": 0.9845,
            "goose": 1.131,
            "faun": 2.0679
          }
        },
        {
          "name": "base64",
          "variant": "optimized",
          "ns": {
            "dew": 131728,
            "dew_cc": 198439,
            "c": 196729,
            "rust": 196360,
            "zig": 193040,
            "goose": 181518,
            "faun": 357453
          },
          "ratios": {
            "dew": 0.6696,
            "dew_cc": 1.0087,
            "c": 1.0,
            "rust": 1.0019,
            "zig": 0.985,
            "goose": 0.9262,
            "faun": 1.8239
          }
        },
        {
          "name": "lz_compress",
          "variant": "idiomatic",
          "ns": {
            "dew": 258562,
            "dew_cc": 290189,
            "c": 189484,
            "rust": 247183,
            "zig": 199551,
            "goose": 266234,
            "faun": 467991
          },
          "ratios": {
            "dew": 1.3646,
            "dew_cc": 1.5315,
            "c": 1.0,
            "rust": 1.3177,
            "zig": 1.0638,
            "goose": 1.4193,
            "faun": 2.4948
          }
        },
        {
          "name": "lz_compress",
          "variant": "optimized",
          "ns": {
            "dew": 189756,
            "dew_cc": 350273,
            "c": 168453,
            "rust": 165668,
            "zig": 167558,
            "goose": 214126,
            "faun": 361429
          },
          "ratios": {
            "dew": 1.1265,
            "dew_cc": 2.0794,
            "c": 1.0,
            "rust": 0.9884,
            "zig": 0.9997,
            "goose": 1.2775,
            "faun": 2.1563
          }
        },
        {
          "name": "expr_eval",
          "variant": "idiomatic",
          "ns": {
            "dew": 342872,
            "dew_cc": 380894,
            "c": 252243,
            "rust": 286116,
            "zig": 236094,
            "goose": 327939,
            "faun": 730349
          },
          "ratios": {
            "dew": 1.3593,
            "dew_cc": 1.51,
            "c": 1.0,
            "rust": 1.1464,
            "zig": 0.9459,
            "goose": 1.3139,
            "faun": 2.9262
          }
        },
        {
          "name": "expr_eval",
          "variant": "optimized",
          "ns": {
            "dew": 243491,
            "dew_cc": 317964,
            "c": 201520,
            "rust": 235811,
            "zig": 229074,
            "goose": 269136,
            "faun": 422846
          },
          "ratios": {
            "dew": 1.2083,
            "dew_cc": 1.5778,
            "c": 1.0,
            "rust": 1.1989,
            "zig": 1.1647,
            "goose": 1.3683,
            "faun": 2.1498
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.1169,
          "dew_cc": 1.1821,
          "c": 1.0,
          "rust": 1.0251,
          "zig": 0.9803,
          "goose": 1.1351,
          "faun": 2.0204
        },
        "idiomatic": {
          "dew": 1.1499,
          "dew_cc": 1.0643,
          "c": 1.0,
          "rust": 1.0299,
          "zig": 0.9108,
          "goose": 1.0373,
          "faun": 2.0222
        },
        "optimized": {
          "dew": 1.0849,
          "dew_cc": 1.3129,
          "c": 1.0,
          "rust": 1.0203,
          "zig": 1.0551,
          "goose": 1.242,
          "faun": 2.0187
        }
      },
      "buildMs": {
        "dew": 24.8,
        "dew_cc": 30.7,
        "c": 389.9,
        "rust": 2331.2,
        "zig": 1447.7,
        "goose": 651.8,
        "faun": 247.6
      },
      "binKiB": {
        "dew": 226.3,
        "dew_cc": 123.8,
        "c": 33.7,
        "rust": 1990.6,
        "zig": 1425.0,
        "goose": 99.6,
        "faun": 82.7
      }
    },
    {
      "id": "04_sorting_search",
      "name": "Sorting & Search",
      "cases": [
        {
          "name": "sort_u64",
          "variant": "idiomatic",
          "ns": {
            "dew": 987891,
            "dew_cc": 3959499,
            "c": 3822355,
            "rust": 932057,
            "zig": 3831401,
            "goose": 1329455,
            "faun": 4868622
          },
          "ratios": {
            "dew": 0.2585,
            "dew_cc": 1.0359,
            "c": 1.0,
            "rust": 0.2451,
            "zig": 1.0076,
            "goose": 0.3496,
            "faun": 1.2804
          }
        },
        {
          "name": "sort_u64",
          "variant": "optimized",
          "ns": {
            "dew": 380046,
            "dew_cc": 614561,
            "c": 468840,
            "rust": 498458,
            "zig": 477982,
            "goose": 562053,
            "faun": 1239310
          },
          "ratios": {
            "dew": 0.8106,
            "dew_cc": 1.3108,
            "c": 1.0,
            "rust": 1.0655,
            "zig": 1.0217,
            "goose": 1.2015,
            "faun": 2.6492
          }
        },
        {
          "name": "sort_u32",
          "variant": "idiomatic",
          "ns": {
            "dew": 915145,
            "dew_cc": 4008481,
            "c": 3767859,
            "rust": 927654,
            "zig": 3490465,
            "goose": 1319201,
            "faun": 4489498
          },
          "ratios": {
            "dew": 0.2429,
            "dew_cc": 1.0639,
            "c": 1.0,
            "rust": 0.2472,
            "zig": 0.9302,
            "goose": 0.3516,
            "faun": 1.1964
          }
        },
        {
          "name": "sort_u32",
          "variant": "optimized",
          "ns": {
            "dew": 321365,
            "dew_cc": 477469,
            "c": 304304,
            "rust": 306114,
            "zig": 303052,
            "goose": 363951,
            "faun": 803999
          },
          "ratios": {
            "dew": 1.0561,
            "dew_cc": 1.5691,
            "c": 1.0,
            "rust": 1.0131,
            "zig": 1.003,
            "goose": 1.2045,
            "faun": 2.6609
          }
        },
        {
          "name": "binary_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 6999471,
            "dew_cc": 7182646,
            "c": 6393082,
            "rust": 6314894,
            "zig": 6555396,
            "goose": 6214345,
            "faun": 10627606
          },
          "ratios": {
            "dew": 1.0949,
            "dew_cc": 1.1235,
            "c": 1.0,
            "rust": 0.9862,
            "zig": 1.0237,
            "goose": 0.9705,
            "faun": 1.6597
          }
        },
        {
          "name": "binary_search",
          "variant": "optimized",
          "ns": {
            "dew": 1925422,
            "dew_cc": 1891986,
            "c": 1852164,
            "rust": 1825619,
            "zig": 1849373,
            "goose": 2036105,
            "faun": 2835033
          },
          "ratios": {
            "dew": 1.0396,
            "dew_cc": 1.0215,
            "c": 1.0,
            "rust": 0.9743,
            "zig": 0.987,
            "goose": 1.0866,
            "faun": 1.513
          }
        },
        {
          "name": "string_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 1370231,
            "dew_cc": 1254473,
            "c": 2710785,
            "rust": 3900853,
            "zig": 2624326,
            "goose": 3986763,
            "faun": 5258890
          },
          "ratios": {
            "dew": 0.5055,
            "dew_cc": 0.4628,
            "c": 1.0,
            "rust": 1.4436,
            "zig": 0.9712,
            "goose": 1.4754,
            "faun": 1.9461
          }
        },
        {
          "name": "string_search",
          "variant": "optimized",
          "ns": {
            "dew": 139553,
            "dew_cc": 404046,
            "c": 244281,
            "rust": 248124,
            "zig": 247434,
            "goose": 2251441,
            "faun": 2477200
          },
          "ratios": {
            "dew": 0.5713,
            "dew_cc": 1.654,
            "c": 1.0,
            "rust": 1.0125,
            "zig": 1.0097,
            "goose": 9.1873,
            "faun": 10.1085
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6038,
          "dew_cc": 1.0899,
          "c": 1.0,
          "rust": 0.742,
          "zig": 0.9938,
          "goose": 1.1237,
          "faun": 2.1922
        },
        "idiomatic": {
          "dew": 0.4318,
          "dew_cc": 0.8701,
          "c": 1.0,
          "rust": 0.5419,
          "zig": 0.9825,
          "goose": 0.6477,
          "faun": 1.4914
        },
        "optimized": {
          "dew": 0.8444,
          "dew_cc": 1.3653,
          "c": 1.0,
          "rust": 1.0158,
          "zig": 1.0053,
          "goose": 1.9496,
          "faun": 3.2223
        }
      },
      "buildMs": {
        "dew": 102.8,
        "dew_cc": 23.6,
        "c": 348.8,
        "rust": 2137.4,
        "zig": 938.3,
        "goose": 496.6,
        "faun": 167.4
      },
      "binKiB": {
        "dew": 450.0,
        "dew_cc": 111.8,
        "c": 29.6,
        "rust": 1983.3,
        "zig": 1215.0,
        "goose": 91.9,
        "faun": 64.3
      }
    },
    {
      "id": "05_graphs",
      "name": "Graphs",
      "cases": [
        {
          "name": "dijkstra",
          "variant": "idiomatic",
          "ns": {
            "dew": 893843,
            "dew_cc": 897863,
            "c": 486939,
            "rust": 710977,
            "zig": 840874,
            "goose": 833443,
            "faun": 1104414
          },
          "ratios": {
            "dew": 1.8356,
            "dew_cc": 1.8439,
            "c": 1.0,
            "rust": 1.4646,
            "zig": 1.7322,
            "goose": 1.7169,
            "faun": 2.275
          }
        },
        {
          "name": "dijkstra",
          "variant": "optimized",
          "ns": {
            "dew": 367656,
            "dew_cc": 413601,
            "c": 364212,
            "rust": 358532,
            "zig": 359155,
            "goose": 394455,
            "faun": 924681
          },
          "ratios": {
            "dew": 1.0095,
            "dew_cc": 1.1356,
            "c": 1.0,
            "rust": 0.9948,
            "zig": 0.9965,
            "goose": 1.0945,
            "faun": 2.5657
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "idiomatic",
          "ns": {
            "dew": 757076,
            "dew_cc": 2471824,
            "c": 2382314,
            "rust": 681443,
            "zig": 2396370,
            "goose": 931038,
            "faun": 4048556
          },
          "ratios": {
            "dew": 0.3178,
            "dew_cc": 1.0376,
            "c": 1.0,
            "rust": 0.2877,
            "zig": 1.0117,
            "goose": 0.3931,
            "faun": 1.7093
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "optimized",
          "ns": {
            "dew": 234800,
            "dew_cc": 264361,
            "c": 197368,
            "rust": 194605,
            "zig": 197737,
            "goose": 385371,
            "faun": 790988
          },
          "ratios": {
            "dew": 1.1897,
            "dew_cc": 1.3394,
            "c": 1.0,
            "rust": 0.9736,
            "zig": 0.9893,
            "goose": 1.9281,
            "faun": 3.9575
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "idiomatic",
          "ns": {
            "dew": 593615,
            "dew_cc": 478462,
            "c": 264420,
            "rust": 355220,
            "zig": 474563,
            "goose": 393169,
            "faun": 775684
          },
          "ratios": {
            "dew": 2.245,
            "dew_cc": 1.8095,
            "c": 1.0,
            "rust": 1.4071,
            "zig": 1.8798,
            "goose": 1.5574,
            "faun": 3.0726
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "optimized",
          "ns": {
            "dew": 116127,
            "dew_cc": 243113,
            "c": 108278,
            "rust": 203898,
            "zig": 97660,
            "goose": 243485,
            "faun": 426588
          },
          "ratios": {
            "dew": 1.0725,
            "dew_cc": 2.2453,
            "c": 1.0,
            "rust": 1.9212,
            "zig": 0.9202,
            "goose": 2.2942,
            "faun": 4.0194
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0911,
          "dew_cc": 1.5093,
          "c": 1.0,
          "rust": 1.0165,
          "zig": 1.2002,
          "goose": 1.3115,
          "faun": 2.8055
        },
        "idiomatic": {
          "dew": 1.0941,
          "dew_cc": 1.5128,
          "c": 1.0,
          "rust": 0.8401,
          "zig": 1.4879,
          "goose": 1.0168,
          "faun": 2.2861
        },
        "optimized": {
          "dew": 1.088,
          "dew_cc": 1.5059,
          "c": 1.0,
          "rust": 1.23,
          "zig": 0.968,
          "goose": 1.6917,
          "faun": 3.4429
        }
      },
      "buildMs": {
        "dew": 29.0,
        "dew_cc": 23.5,
        "c": 207.7,
        "rust": 2003.2,
        "zig": 791.1,
        "goose": 591.3,
        "faun": 153.7
      },
      "binKiB": {
        "dew": 270.3,
        "dew_cc": 115.8,
        "c": 33.3,
        "rust": 1969.3,
        "zig": 1231.2,
        "goose": 95.1,
        "faun": 59.4
      }
    },
    {
      "id": "06_stdlib_collections",
      "name": "Stdlib",
      "cases": [
        {
          "name": "hashmap_u64",
          "variant": "idiomatic",
          "ns": {
            "dew": 2603970,
            "dew_cc": 3185071,
            "c": 3242275,
            "rust": 1831971,
            "zig": 4478707,
            "goose": 2253744,
            "faun": 5541862
          },
          "ratios": {
            "dew": 0.8031,
            "dew_cc": 0.9824,
            "c": 1.0,
            "rust": 0.5105,
            "zig": 1.248,
            "goose": 0.628,
            "faun": 1.5442
          }
        },
        {
          "name": "hashmap_u64",
          "variant": "optimized",
          "ns": {
            "dew": 1103085,
            "dew_cc": 1237979,
            "c": 1052633,
            "rust": 1063961,
            "zig": 1049546,
            "goose": 1095051,
            "faun": 3056236
          },
          "ratios": {
            "dew": 1.0479,
            "dew_cc": 1.1761,
            "c": 1.0,
            "rust": 1.0103,
            "zig": 0.9966,
            "goose": 1.0398,
            "faun": 2.9021
          }
        },
        {
          "name": "hashmap_str",
          "variant": "idiomatic",
          "ns": {
            "dew": 446457,
            "dew_cc": 616807,
            "c": 371112,
            "rust": 1672959,
            "zig": 323204,
            "goose": 274560,
            "faun": 2063159
          },
          "ratios": {
            "dew": 1.203,
            "dew_cc": 1.6621,
            "c": 1.0,
            "rust": 4.5171,
            "zig": 0.8727,
            "goose": 0.7413,
            "faun": 5.5707
          }
        },
        {
          "name": "hashmap_str",
          "variant": "optimized",
          "ns": {
            "dew": 154778,
            "dew_cc": 168437,
            "c": 166217,
            "rust": 154022,
            "zig": 147587,
            "goose": 237604,
            "faun": 339086
          },
          "ratios": {
            "dew": 0.9312,
            "dew_cc": 1.0134,
            "c": 1.0,
            "rust": 0.9363,
            "zig": 0.8972,
            "goose": 1.4445,
            "faun": 2.0614
          }
        },
        {
          "name": "btree_ordered",
          "variant": "stdlib",
          "ns": {
            "dew": 3661222,
            "dew_cc": 4670300,
            "c": 4164745,
            "rust": 3554180,
            "zig": 4350189,
            "goose": 4088992,
            "faun": 8459804
          },
          "ratios": {
            "dew": 0.8791,
            "dew_cc": 1.1214,
            "c": 1.0,
            "rust": 0.8535,
            "zig": 1.0446,
            "goose": 0.9819,
            "faun": 2.0314
          }
        },
        {
          "name": "bitset_ops",
          "variant": "idiomatic",
          "ns": {
            "dew": 541993,
            "dew_cc": 576825,
            "c": 735336,
            "rust": 744780,
            "zig": 2121791,
            "goose": 2903593,
            "faun": 4601678
          },
          "ratios": {
            "dew": 0.7371,
            "dew_cc": 0.7844,
            "c": 1.0,
            "rust": 1.0078,
            "zig": 2.871,
            "goose": 3.9289,
            "faun": 6.2265
          }
        },
        {
          "name": "bitset_ops",
          "variant": "optimized",
          "ns": {
            "dew": 454917,
            "dew_cc": 571725,
            "c": 564888,
            "rust": 554539,
            "zig": 562375,
            "goose": 461211,
            "faun": 599830
          },
          "ratios": {
            "dew": 0.8053,
            "dew_cc": 1.0121,
            "c": 1.0,
            "rust": 0.9882,
            "zig": 1.0021,
            "goose": 0.8219,
            "faun": 1.0689
          }
        },
        {
          "name": "lru_cache",
          "variant": "stdlib",
          "ns": {
            "dew": 1591938,
            "dew_cc": 833012,
            "c": 598118,
            "rust": 718114,
            "zig": 2620270,
            "goose": 887387,
            "faun": 995221
          },
          "ratios": {
            "dew": 2.6616,
            "dew_cc": 1.3927,
            "c": 1.0,
            "rust": 1.2057,
            "zig": 4.3994,
            "goose": 1.4899,
            "faun": 1.671
          }
        },
        {
          "name": "fenwick_tree",
          "variant": "stdlib",
          "ns": {
            "dew": 2721784,
            "dew_cc": 2527943,
            "c": 3646080,
            "rust": 2625362,
            "zig": 3675819,
            "goose": 2906635,
            "faun": 2876754
          },
          "ratios": {
            "dew": 0.7465,
            "dew_cc": 0.6933,
            "c": 1.0,
            "rust": 0.7275,
            "zig": 1.0186,
            "goose": 0.8055,
            "faun": 0.7972
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9975,
          "dew_cc": 1.0588,
          "c": 1.0,
          "rust": 1.0555,
          "zig": 1.3311,
          "goose": 1.1149,
          "faun": 2.1363
        },
        "idiomatic": {
          "dew": 1.037,
          "dew_cc": 1.056,
          "c": 1.0,
          "rust": 1.0967,
          "zig": 1.564,
          "goose": 1.1365,
          "faun": 2.2919
        },
        "optimized": {
          "dew": 0.9228,
          "dew_cc": 1.0645,
          "c": 1.0,
          "rust": 0.9778,
          "zig": 0.9641,
          "goose": 1.0727,
          "faun": 1.8561
        }
      },
      "buildMs": {
        "dew": 22.4,
        "dew_cc": 31.3,
        "c": 405.4,
        "rust": 2486.3,
        "zig": 1023.0,
        "goose": 684.2,
        "faun": 222.1
      },
      "binKiB": {
        "dew": 230.3,
        "dew_cc": 127.9,
        "c": 33.7,
        "rust": 2002.1,
        "zig": 1268.0,
        "goose": 103.6,
        "faun": 106.5
      }
    },
    {
      "id": "07_numerical_linalg",
      "name": "Linear Algebra",
      "cases": [
        {
          "name": "lu_solve",
          "variant": "idiomatic",
          "ns": {
            "dew": 155253,
            "dew_cc": 165691,
            "c": 107354,
            "rust": 351490,
            "zig": 230895,
            "goose": 205770,
            "faun": 399104
          },
          "ratios": {
            "dew": 1.4462,
            "dew_cc": 1.5434,
            "c": 1.0,
            "rust": 3.2163,
            "zig": 2.1128,
            "goose": 1.8829,
            "faun": 3.652
          }
        },
        {
          "name": "lu_solve",
          "variant": "optimized",
          "ns": {
            "dew": 93972,
            "dew_cc": 97829,
            "c": 85705,
            "rust": 78663,
            "zig": 68760,
            "goose": 184707,
            "faun": 293151
          },
          "ratios": {
            "dew": 1.0965,
            "dew_cc": 1.1415,
            "c": 1.0,
            "rust": 0.9201,
            "zig": 0.8042,
            "goose": 2.1604,
            "faun": 3.4287
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "idiomatic",
          "ns": {
            "dew": 177688,
            "dew_cc": 188252,
            "c": 261738,
            "rust": 261808,
            "zig": 840576,
            "goose": 557115,
            "faun": 1994889
          },
          "ratios": {
            "dew": 0.6789,
            "dew_cc": 0.7192,
            "c": 1.0,
            "rust": 1.0168,
            "zig": 3.2645,
            "goose": 2.1636,
            "faun": 7.7475
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "optimized",
          "ns": {
            "dew": 95100,
            "dew_cc": 137346,
            "c": 114996,
            "rust": 109695,
            "zig": 108361,
            "goose": 189205,
            "faun": 427858
          },
          "ratios": {
            "dew": 0.827,
            "dew_cc": 1.1944,
            "c": 1.0,
            "rust": 0.9796,
            "zig": 0.9677,
            "goose": 1.6896,
            "faun": 3.8208
          }
        },
        {
          "name": "prefix_hist",
          "variant": "idiomatic",
          "ns": {
            "dew": 98041,
            "dew_cc": 176596,
            "c": 122269,
            "rust": 136460,
            "zig": 707956,
            "goose": 137031,
            "faun": 789713
          },
          "ratios": {
            "dew": 0.8018,
            "dew_cc": 1.4443,
            "c": 1.0,
            "rust": 1.1127,
            "zig": 5.7728,
            "goose": 1.1174,
            "faun": 6.4394
          }
        },
        {
          "name": "prefix_hist",
          "variant": "optimized",
          "ns": {
            "dew": 119046,
            "dew_cc": 126825,
            "c": 94066,
            "rust": 94888,
            "zig": 103231,
            "goose": 88831,
            "faun": 241885
          },
          "ratios": {
            "dew": 1.2656,
            "dew_cc": 1.3483,
            "c": 1.0,
            "rust": 1.0094,
            "zig": 1.0981,
            "goose": 0.9449,
            "faun": 2.573
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "idiomatic",
          "ns": {
            "dew": 4327287,
            "dew_cc": 4277139,
            "c": 3796630,
            "rust": 3138789,
            "zig": 3137026,
            "goose": 3900748,
            "faun": 9000099
          },
          "ratios": {
            "dew": 1.1398,
            "dew_cc": 1.1266,
            "c": 1.0,
            "rust": 0.8326,
            "zig": 0.8321,
            "goose": 1.0347,
            "faun": 2.3874
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "optimized",
          "ns": {
            "dew": 1046606,
            "dew_cc": 1564527,
            "c": 1337888,
            "rust": 1334466,
            "zig": 1329831,
            "goose": 2406897,
            "faun": 2706256
          },
          "ratios": {
            "dew": 0.7823,
            "dew_cc": 1.1694,
            "c": 1.0,
            "rust": 1.0053,
            "zig": 1.0018,
            "goose": 1.8132,
            "faun": 2.0387
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9733,
          "dew_cc": 1.1848,
          "c": 1.0,
          "rust": 1.1359,
          "zig": 1.5191,
          "goose": 1.5263,
          "faun": 3.6261
        },
        "idiomatic": {
          "dew": 0.9733,
          "dew_cc": 1.1593,
          "c": 1.0,
          "rust": 1.3193,
          "zig": 2.3992,
          "goose": 1.4732,
          "faun": 4.5668
        },
        "optimized": {
          "dew": 0.9734,
          "dew_cc": 1.2109,
          "c": 1.0,
          "rust": 0.9779,
          "zig": 0.9619,
          "goose": 1.5814,
          "faun": 2.8792
        }
      },
      "buildMs": {
        "dew": 14.9,
        "dew_cc": 25.8,
        "c": 361.8,
        "rust": 2169.1,
        "zig": 658.5,
        "goose": 409.6,
        "faun": 187.3
      },
      "binKiB": {
        "dew": 202.3,
        "dew_cc": 119.8,
        "c": 33.7,
        "rust": 1977.1,
        "zig": 1168.7,
        "goose": 95.5,
        "faun": 49.9
      }
    },
    {
      "id": "08_codecs_hashing",
      "name": "Hashing & UTF-8",
      "cases": [
        {
          "name": "crc32",
          "variant": "idiomatic",
          "ns": {
            "dew": 1770055,
            "dew_cc": 1780047,
            "c": 1759006,
            "rust": 1760845,
            "zig": 1758300,
            "goose": 1758011,
            "faun": 1983012
          },
          "ratios": {
            "dew": 1.0063,
            "dew_cc": 1.012,
            "c": 1.0,
            "rust": 1.002,
            "zig": 1.0006,
            "goose": 1.0004,
            "faun": 1.1285
          }
        },
        {
          "name": "crc32",
          "variant": "optimized",
          "ns": {
            "dew": 323913,
            "dew_cc": 362118,
            "c": 318655,
            "rust": 489667,
            "zig": 309520,
            "goose": 288730,
            "faun": 410412
          },
          "ratios": {
            "dew": 1.0165,
            "dew_cc": 1.1364,
            "c": 1.0,
            "rust": 1.544,
            "zig": 0.9759,
            "goose": 0.9104,
            "faun": 1.2941
          }
        },
        {
          "name": "xxhash64",
          "variant": "idiomatic",
          "ns": {
            "dew": 56563,
            "dew_cc": 57076,
            "c": 56545,
            "rust": 229177,
            "zig": 56272,
            "goose": 195680,
            "faun": 388632
          },
          "ratios": {
            "dew": 1.0003,
            "dew_cc": 1.0094,
            "c": 1.0,
            "rust": 4.0832,
            "zig": 1.0026,
            "goose": 3.4864,
            "faun": 6.9242
          }
        },
        {
          "name": "xxhash64",
          "variant": "optimized",
          "ns": {
            "dew": 56597,
            "dew_cc": 57037,
            "c": 56496,
            "rust": 56664,
            "zig": 56268,
            "goose": 185615,
            "faun": 94917
          },
          "ratios": {
            "dew": 1.0018,
            "dew_cc": 1.0096,
            "c": 1.0,
            "rust": 1.0092,
            "zig": 1.0021,
            "goose": 3.3058,
            "faun": 1.6904
          }
        },
        {
          "name": "varint_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 1258181,
            "dew_cc": 1198033,
            "c": 1077078,
            "rust": 1271167,
            "zig": 1111618,
            "goose": 1237192,
            "faun": 1882201
          },
          "ratios": {
            "dew": 1.1681,
            "dew_cc": 1.1123,
            "c": 1.0,
            "rust": 1.1797,
            "zig": 1.0316,
            "goose": 1.1481,
            "faun": 1.7467
          }
        },
        {
          "name": "varint_codec",
          "variant": "optimized",
          "ns": {
            "dew": 899237,
            "dew_cc": 816815,
            "c": 843584,
            "rust": 844485,
            "zig": 854559,
            "goose": 728374,
            "faun": 1488247
          },
          "ratios": {
            "dew": 1.066,
            "dew_cc": 0.9683,
            "c": 1.0,
            "rust": 1.0025,
            "zig": 1.0145,
            "goose": 0.8647,
            "faun": 1.7667
          }
        },
        {
          "name": "utf8_count",
          "variant": "idiomatic",
          "ns": {
            "dew": 153107,
            "dew_cc": 148125,
            "c": 158653,
            "rust": 184058,
            "zig": 178764,
            "goose": 128966,
            "faun": 452976
          },
          "ratios": {
            "dew": 0.965,
            "dew_cc": 0.9336,
            "c": 1.0,
            "rust": 1.1649,
            "zig": 1.1314,
            "goose": 0.8163,
            "faun": 2.867
          }
        },
        {
          "name": "utf8_count",
          "variant": "optimized",
          "ns": {
            "dew": 25049,
            "dew_cc": 27003,
            "c": 23141,
            "rust": 22237,
            "zig": 22810,
            "goose": 51070,
            "faun": 109914
          },
          "ratios": {
            "dew": 1.0825,
            "dew_cc": 1.1669,
            "c": 1.0,
            "rust": 0.9634,
            "zig": 0.9882,
            "goose": 2.2125,
            "faun": 4.7619
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0366,
          "dew_cc": 1.0406,
          "c": 1.0,
          "rust": 1.306,
          "zig": 1.0174,
          "goose": 1.4432,
          "faun": 2.276
        },
        "idiomatic": {
          "dew": 1.0321,
          "dew_cc": 1.0149,
          "c": 1.0,
          "rust": 1.5399,
          "zig": 1.0402,
          "goose": 1.3446,
          "faun": 2.5011
        },
        "optimized": {
          "dew": 1.0412,
          "dew_cc": 1.067,
          "c": 1.0,
          "rust": 1.1076,
          "zig": 0.9951,
          "goose": 1.549,
          "faun": 2.0712
        }
      },
      "buildMs": {
        "dew": 13.0,
        "dew_cc": 24.0,
        "c": 312.2,
        "rust": 2135.4,
        "zig": 594.5,
        "goose": 386.2,
        "faun": 154.0
      },
      "binKiB": {
        "dew": 186.3,
        "dew_cc": 107.7,
        "c": 25.2,
        "rust": 1972.7,
        "zig": 1136.3,
        "goose": 87.2,
        "faun": 45.5
      }
    },
    {
      "id": "09_dp_search",
      "name": "DP & Search",
      "cases": [
        {
          "name": "knapsack_dp",
          "variant": "idiomatic",
          "ns": {
            "dew": 51613,
            "dew_cc": 49439,
            "c": 280704,
            "rust": 296631,
            "zig": 313489,
            "goose": 240805,
            "faun": 797005
          },
          "ratios": {
            "dew": 0.1839,
            "dew_cc": 0.1761,
            "c": 1.0,
            "rust": 1.0579,
            "zig": 1.118,
            "goose": 0.8588,
            "faun": 2.8423
          }
        },
        {
          "name": "knapsack_dp",
          "variant": "optimized",
          "ns": {
            "dew": 43332,
            "dew_cc": 41070,
            "c": 41674,
            "rust": 42462,
            "zig": 41531,
            "goose": 149440,
            "faun": 532925
          },
          "ratios": {
            "dew": 1.0398,
            "dew_cc": 0.9855,
            "c": 1.0,
            "rust": 1.0466,
            "zig": 1.0237,
            "goose": 3.6834,
            "faun": 13.1356
          }
        },
        {
          "name": "edit_distance",
          "variant": "idiomatic",
          "ns": {
            "dew": 289006,
            "dew_cc": 288092,
            "c": 551246,
            "rust": 542386,
            "zig": 527627,
            "goose": 274841,
            "faun": 433133
          },
          "ratios": {
            "dew": 0.5243,
            "dew_cc": 0.5226,
            "c": 1.0,
            "rust": 0.9818,
            "zig": 0.9551,
            "goose": 0.4975,
            "faun": 0.784
          }
        },
        {
          "name": "edit_distance",
          "variant": "optimized",
          "ns": {
            "dew": 13220,
            "dew_cc": 13337,
            "c": 12123,
            "rust": 11911,
            "zig": 12731,
            "goose": 12324,
            "faun": 15468
          },
          "ratios": {
            "dew": 1.0905,
            "dew_cc": 1.1001,
            "c": 1.0,
            "rust": 0.966,
            "zig": 1.0325,
            "goose": 0.9995,
            "faun": 1.2545
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "idiomatic",
          "ns": {
            "dew": 34988240,
            "dew_cc": 36317066,
            "c": 26698674,
            "rust": 29047242,
            "zig": 28086688,
            "goose": 27539079,
            "faun": 41552717
          },
          "ratios": {
            "dew": 1.3105,
            "dew_cc": 1.3603,
            "c": 1.0,
            "rust": 1.0612,
            "zig": 1.0261,
            "goose": 1.0061,
            "faun": 1.5181
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "optimized",
          "ns": {
            "dew": 2056803,
            "dew_cc": 2071862,
            "c": 1712971,
            "rust": 1733635,
            "zig": 1893437,
            "goose": 1682501,
            "faun": 1828552
          },
          "ratios": {
            "dew": 1.2007,
            "dew_cc": 1.2095,
            "c": 1.0,
            "rust": 0.9977,
            "zig": 1.0896,
            "goose": 0.9682,
            "faun": 1.0523
          }
        },
        {
          "name": "astar_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 1446577,
            "dew_cc": 2025242,
            "c": 1479968,
            "rust": 1061596,
            "zig": 1644634,
            "goose": 1386945,
            "faun": 1857153
          },
          "ratios": {
            "dew": 0.9774,
            "dew_cc": 1.3684,
            "c": 1.0,
            "rust": 0.713,
            "zig": 1.1046,
            "goose": 0.9315,
            "faun": 1.2473
          }
        },
        {
          "name": "astar_grid",
          "variant": "optimized",
          "ns": {
            "dew": 1030291,
            "dew_cc": 977926,
            "c": 892496,
            "rust": 858739,
            "zig": 832206,
            "goose": 922754,
            "faun": 1918352
          },
          "ratios": {
            "dew": 1.1544,
            "dew_cc": 1.0957,
            "c": 1.0,
            "rust": 0.9608,
            "zig": 0.9311,
            "goose": 1.0324,
            "faun": 2.1462
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8147,
          "dew_cc": 0.8393,
          "c": 1.0,
          "rust": 0.9665,
          "zig": 1.0331,
          "goose": 1.0496,
          "faun": 1.8815
        },
        "idiomatic": {
          "dew": 0.5928,
          "dew_cc": 0.6433,
          "c": 1.0,
          "rust": 0.9415,
          "zig": 1.0489,
          "goose": 0.7955,
          "faun": 1.4332
        },
        "optimized": {
          "dew": 1.1197,
          "dew_cc": 1.0948,
          "c": 1.0,
          "rust": 0.9922,
          "zig": 1.0176,
          "goose": 1.385,
          "faun": 2.4699
        }
      },
      "buildMs": {
        "dew": 15.4,
        "dew_cc": 22.9,
        "c": 343.0,
        "rust": 2130.5,
        "zig": 669.7,
        "goose": 437.5,
        "faun": 185.1
      },
      "binKiB": {
        "dew": 194.3,
        "dew_cc": 111.8,
        "c": 33.6,
        "rust": 1978.0,
        "zig": 1157.4,
        "goose": 91.3,
        "faun": 60.8
      }
    },
    {
      "id": "10_text_encoding",
      "name": "Text & Routing",
      "cases": [
        {
          "name": "huffman_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 2624222,
            "dew_cc": 2723655,
            "c": 2358731,
            "rust": 2479608,
            "zig": 2422185,
            "goose": 2372878,
            "faun": 4168308
          },
          "ratios": {
            "dew": 1.1126,
            "dew_cc": 1.1547,
            "c": 1.0,
            "rust": 1.0505,
            "zig": 1.0262,
            "goose": 1.0053,
            "faun": 1.766
          }
        },
        {
          "name": "huffman_codec",
          "variant": "optimized",
          "ns": {
            "dew": 385623,
            "dew_cc": 509548,
            "c": 382914,
            "rust": 433452,
            "zig": 448422,
            "goose": 470115,
            "faun": 608173
          },
          "ratios": {
            "dew": 1.0071,
            "dew_cc": 1.3307,
            "c": 1.0,
            "rust": 1.1447,
            "zig": 1.1842,
            "goose": 1.2415,
            "faun": 1.6061
          }
        },
        {
          "name": "hex_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 1766119,
            "dew_cc": 216848,
            "c": 3217903,
            "rust": 3819956,
            "zig": 3539052,
            "goose": 3399073,
            "faun": 4773097
          },
          "ratios": {
            "dew": 0.5488,
            "dew_cc": 0.0674,
            "c": 1.0,
            "rust": 1.1665,
            "zig": 1.0807,
            "goose": 1.038,
            "faun": 1.4576
          }
        },
        {
          "name": "hex_codec",
          "variant": "optimized",
          "ns": {
            "dew": 177123,
            "dew_cc": 233748,
            "c": 396974,
            "rust": 407531,
            "zig": 459258,
            "goose": 439808,
            "faun": 1253148
          },
          "ratios": {
            "dew": 0.4462,
            "dew_cc": 0.5888,
            "c": 1.0,
            "rust": 1.0226,
            "zig": 1.1524,
            "goose": 1.1036,
            "faun": 3.1444
          }
        },
        {
          "name": "glob_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 37196789,
            "dew_cc": 32635239,
            "c": 81397128,
            "rust": 99695501,
            "zig": 66209300,
            "goose": 86886777,
            "faun": 154862135
          },
          "ratios": {
            "dew": 0.457,
            "dew_cc": 0.4009,
            "c": 1.0,
            "rust": 1.2272,
            "zig": 0.815,
            "goose": 1.0696,
            "faun": 1.9063
          }
        },
        {
          "name": "glob_match",
          "variant": "optimized",
          "ns": {
            "dew": 1570758,
            "dew_cc": 1543774,
            "c": 1507842,
            "rust": 1477963,
            "zig": 1141925,
            "goose": 1286107,
            "faun": 2582992
          },
          "ratios": {
            "dew": 1.0417,
            "dew_cc": 1.0238,
            "c": 1.0,
            "rust": 0.9891,
            "zig": 0.7642,
            "goose": 0.8607,
            "faun": 1.7285
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 5215359,
            "dew_cc": 3632608,
            "c": 3065246,
            "rust": 3293748,
            "zig": 3457796,
            "goose": 4851835,
            "faun": 6473296
          },
          "ratios": {
            "dew": 1.7014,
            "dew_cc": 1.1851,
            "c": 1.0,
            "rust": 1.0759,
            "zig": 1.1295,
            "goose": 1.5849,
            "faun": 2.1145
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "optimized",
          "ns": {
            "dew": 106795,
            "dew_cc": 133903,
            "c": 105415,
            "rust": 139536,
            "zig": 108826,
            "goose": 108136,
            "faun": 290127
          },
          "ratios": {
            "dew": 1.0131,
            "dew_cc": 1.2702,
            "c": 1.0,
            "rust": 1.3309,
            "zig": 1.038,
            "goose": 1.0314,
            "faun": 2.7672
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.83,
          "dew_cc": 0.6638,
          "c": 1.0,
          "rust": 1.121,
          "zig": 1.0126,
          "goose": 1.1005,
          "faun": 1.9947
        },
        "idiomatic": {
          "dew": 0.8301,
          "dew_cc": 0.4385,
          "c": 1.0,
          "rust": 1.1278,
          "zig": 1.0052,
          "goose": 1.1533,
          "faun": 1.7948
        },
        "optimized": {
          "dew": 0.8298,
          "dew_cc": 1.0047,
          "c": 1.0,
          "rust": 1.1142,
          "zig": 1.02,
          "goose": 1.0502,
          "faun": 2.2169
        }
      },
      "buildMs": {
        "dew": 18.3,
        "dew_cc": 26.9,
        "c": 266.8,
        "rust": 2230.4,
        "zig": 817.6,
        "goose": 639.4,
        "faun": 208.1
      },
      "binKiB": {
        "dew": 218.3,
        "dew_cc": 120.2,
        "c": 38.4,
        "rust": 1983.9,
        "zig": 1194.3,
        "goose": 108.0,
        "faun": 74.4
      }
    },
    {
      "id": "11_geometry_spatial",
      "name": "Geometry",
      "cases": [
        {
          "name": "convex_hull",
          "variant": "idiomatic",
          "ns": {
            "dew": 1549057,
            "dew_cc": 3378495,
            "c": 3373245,
            "rust": 1453644,
            "zig": 3312663,
            "goose": 1693588,
            "faun": 4678650
          },
          "ratios": {
            "dew": 0.4592,
            "dew_cc": 1.0016,
            "c": 1.0,
            "rust": 0.4305,
            "zig": 0.981,
            "goose": 0.5015,
            "faun": 1.3855
          }
        },
        {
          "name": "convex_hull",
          "variant": "optimized",
          "ns": {
            "dew": 51172,
            "dew_cc": 264584,
            "c": 210648,
            "rust": 208256,
            "zig": 238621,
            "goose": 228847,
            "faun": 298858
          },
          "ratios": {
            "dew": 0.2429,
            "dew_cc": 1.256,
            "c": 1.0,
            "rust": 0.9946,
            "zig": 1.1396,
            "goose": 1.093,
            "faun": 1.4273
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "idiomatic",
          "ns": {
            "dew": 273033,
            "dew_cc": 323290,
            "c": 1563347,
            "rust": 2238557,
            "zig": 1826524,
            "goose": 1825144,
            "faun": 2518219
          },
          "ratios": {
            "dew": 0.1746,
            "dew_cc": 0.2068,
            "c": 1.0,
            "rust": 1.4421,
            "zig": 1.1766,
            "goose": 1.1757,
            "faun": 1.6222
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "optimized",
          "ns": {
            "dew": 18902,
            "dew_cc": 25280,
            "c": 17230,
            "rust": 20116,
            "zig": 20164,
            "goose": 20014,
            "faun": 28170
          },
          "ratios": {
            "dew": 1.097,
            "dew_cc": 1.4672,
            "c": 1.0,
            "rust": 1.1737,
            "zig": 1.1765,
            "goose": 1.1677,
            "faun": 1.6436
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "idiomatic",
          "ns": {
            "dew": 37200787,
            "dew_cc": 33820716,
            "c": 29838264,
            "rust": 33450936,
            "zig": 29444558,
            "goose": 27800810,
            "faun": 48304652
          },
          "ratios": {
            "dew": 1.2467,
            "dew_cc": 1.1335,
            "c": 1.0,
            "rust": 1.1188,
            "zig": 0.9848,
            "goose": 0.9298,
            "faun": 1.6156
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "optimized",
          "ns": {
            "dew": 1467972,
            "dew_cc": 1439653,
            "c": 1527857,
            "rust": 1410863,
            "zig": 1549221,
            "goose": 1462004,
            "faun": 2563077
          },
          "ratios": {
            "dew": 0.9608,
            "dew_cc": 0.9423,
            "c": 1.0,
            "rust": 0.9268,
            "zig": 1.0176,
            "goose": 0.9604,
            "faun": 1.6836
          }
        },
        {
          "name": "triangle_raster",
          "variant": "idiomatic",
          "ns": {
            "dew": 1861499,
            "dew_cc": 1053418,
            "c": 1000912,
            "rust": 1645468,
            "zig": 1710354,
            "goose": 1588636,
            "faun": 5425187
          },
          "ratios": {
            "dew": 1.8598,
            "dew_cc": 1.0525,
            "c": 1.0,
            "rust": 1.6403,
            "zig": 1.7049,
            "goose": 1.5836,
            "faun": 5.408
          }
        },
        {
          "name": "triangle_raster",
          "variant": "optimized",
          "ns": {
            "dew": 339451,
            "dew_cc": 364829,
            "c": 316182,
            "rust": 317441,
            "zig": 306668,
            "goose": 844530,
            "faun": 1273845
          },
          "ratios": {
            "dew": 1.0736,
            "dew_cc": 1.1539,
            "c": 1.0,
            "rust": 1.0071,
            "zig": 0.9729,
            "goose": 2.6792,
            "faun": 4.0412
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6895,
          "dew_cc": 0.9159,
          "c": 1.0,
          "rust": 1.0274,
          "zig": 1.1254,
          "goose": 1.1399,
          "faun": 2.0512
        },
        "idiomatic": {
          "dew": 0.6566,
          "dew_cc": 0.7051,
          "c": 1.0,
          "rust": 1.0331,
          "zig": 1.1799,
          "goose": 0.9653,
          "faun": 2.1051
        },
        "optimized": {
          "dew": 0.7241,
          "dew_cc": 1.1898,
          "c": 1.0,
          "rust": 1.0217,
          "zig": 1.0734,
          "goose": 1.3462,
          "faun": 1.9988
        }
      },
      "buildMs": {
        "dew": 34.6,
        "dew_cc": 25.4,
        "c": 378.6,
        "rust": 2272.2,
        "zig": 10628.5,
        "goose": 687.8,
        "faun": 184.8
      },
      "binKiB": {
        "dew": 298.3,
        "dew_cc": 115.6,
        "c": 38.2,
        "rust": 1987.2,
        "zig": 4138.5,
        "goose": 103.5,
        "faun": 66.4
      }
    },
    {
      "id": "12_math_sim",
      "name": "Math & Sim",
      "cases": [
        {
          "name": "bigint_mul",
          "variant": "idiomatic",
          "ns": {
            "dew": 1139260,
            "dew_cc": 1263387,
            "c": 1005320,
            "rust": 1079491,
            "zig": 1024735,
            "goose": 1075943,
            "faun": 1832817
          },
          "ratios": {
            "dew": 1.1332,
            "dew_cc": 1.2567,
            "c": 1.0,
            "rust": 1.0556,
            "zig": 1.0021,
            "goose": 1.0521,
            "faun": 1.7923
          }
        },
        {
          "name": "bigint_mul",
          "variant": "optimized",
          "ns": {
            "dew": 292188,
            "dew_cc": 295174,
            "c": 352689,
            "rust": 350576,
            "zig": 319592,
            "goose": 517374,
            "faun": 982600
          },
          "ratios": {
            "dew": 0.8285,
            "dew_cc": 0.8369,
            "c": 1.0,
            "rust": 0.9701,
            "zig": 0.8844,
            "goose": 1.4317,
            "faun": 2.719
          }
        },
        {
          "name": "game_of_life",
          "variant": "idiomatic",
          "ns": {
            "dew": 14736328,
            "dew_cc": 582765,
            "c": 13341157,
            "rust": 26920767,
            "zig": 17455023,
            "goose": 13239383,
            "faun": 24072986
          },
          "ratios": {
            "dew": 1.1046,
            "dew_cc": 0.0437,
            "c": 1.0,
            "rust": 1.9716,
            "zig": 1.2783,
            "goose": 0.9696,
            "faun": 1.763
          }
        },
        {
          "name": "game_of_life",
          "variant": "optimized",
          "ns": {
            "dew": 55937,
            "dew_cc": 56062,
            "c": 99559,
            "rust": 94940,
            "zig": 95973,
            "goose": 446257,
            "faun": 354379
          },
          "ratios": {
            "dew": 0.5618,
            "dew_cc": 0.5631,
            "c": 1.0,
            "rust": 0.9474,
            "zig": 0.9577,
            "goose": 4.453,
            "faun": 3.5362
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "idiomatic",
          "ns": {
            "dew": 2578927,
            "dew_cc": 2149545,
            "c": 1693149,
            "rust": 2864854,
            "zig": 1894081,
            "goose": 3531280,
            "faun": 6233265
          },
          "ratios": {
            "dew": 1.5232,
            "dew_cc": 1.2696,
            "c": 1.0,
            "rust": 1.6851,
            "zig": 1.1141,
            "goose": 2.0772,
            "faun": 3.6665
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "optimized",
          "ns": {
            "dew": 577991,
            "dew_cc": 699051,
            "c": 549965,
            "rust": 602247,
            "zig": 550245,
            "goose": 1205962,
            "faun": 2747720
          },
          "ratios": {
            "dew": 1.051,
            "dew_cc": 1.2711,
            "c": 1.0,
            "rust": 1.0836,
            "zig": 0.99,
            "goose": 2.1698,
            "faun": 4.9438
          }
        },
        {
          "name": "bloom_filter",
          "variant": "idiomatic",
          "ns": {
            "dew": 638910,
            "dew_cc": 664441,
            "c": 1247246,
            "rust": 1306025,
            "zig": 1220355,
            "goose": 1332609,
            "faun": 2378375
          },
          "ratios": {
            "dew": 0.5123,
            "dew_cc": 0.5327,
            "c": 1.0,
            "rust": 1.047,
            "zig": 0.9783,
            "goose": 1.0683,
            "faun": 1.9067
          }
        },
        {
          "name": "bloom_filter",
          "variant": "optimized",
          "ns": {
            "dew": 641282,
            "dew_cc": 792784,
            "c": 560913,
            "rust": 578034,
            "zig": 681452,
            "goose": 720171,
            "faun": 886033
          },
          "ratios": {
            "dew": 1.1433,
            "dew_cc": 1.4134,
            "c": 1.0,
            "rust": 1.0226,
            "zig": 1.2056,
            "goose": 1.2741,
            "faun": 1.5675
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9272,
          "dew_cc": 0.6489,
          "c": 1.0,
          "rust": 1.1792,
          "zig": 1.044,
          "goose": 1.5853,
          "faun": 2.5238
        },
        "idiomatic": {
          "dew": 0.9941,
          "dew_cc": 0.439,
          "c": 1.0,
          "rust": 1.3843,
          "zig": 1.087,
          "goose": 1.2266,
          "faun": 2.168
        },
        "optimized": {
          "dew": 0.8648,
          "dew_cc": 0.9592,
          "c": 1.0,
          "rust": 1.0046,
          "zig": 1.0027,
          "goose": 2.049,
          "faun": 2.938
        }
      },
      "buildMs": {
        "dew": 14.9,
        "dew_cc": 29.5,
        "c": 442.9,
        "rust": 2173.2,
        "zig": 744.9,
        "goose": 418.7,
        "faun": 201.7
      },
      "binKiB": {
        "dew": 202.3,
        "dew_cc": 119.8,
        "c": 38.0,
        "rust": 1980.7,
        "zig": 1187.2,
        "goose": 99.3,
        "faun": 65.6
      }
    },
    {
      "id": "13_automata_sat",
      "name": "Automata & SAT",
      "cases": [
        {
          "name": "aho_corasick",
          "variant": "idiomatic",
          "ns": {
            "dew": 1003458,
            "dew_cc": 1018290,
            "c": 826681,
            "rust": 795905,
            "zig": 1015427,
            "goose": 797121,
            "faun": 1649681
          },
          "ratios": {
            "dew": 1.2138,
            "dew_cc": 1.2318,
            "c": 1.0,
            "rust": 0.9528,
            "zig": 1.2156,
            "goose": 0.9543,
            "faun": 1.9749
          }
        },
        {
          "name": "aho_corasick",
          "variant": "optimized",
          "ns": {
            "dew": 354274,
            "dew_cc": 417223,
            "c": 331102,
            "rust": 339830,
            "zig": 314941,
            "goose": 324813,
            "faun": 648911
          },
          "ratios": {
            "dew": 1.07,
            "dew_cc": 1.2601,
            "c": 1.0,
            "rust": 1.0047,
            "zig": 0.9312,
            "goose": 0.9603,
            "faun": 1.9186
          }
        },
        {
          "name": "suffix_array",
          "variant": "idiomatic",
          "ns": {
            "dew": 741565,
            "dew_cc": 791245,
            "c": 527283,
            "rust": 644940,
            "zig": 656389,
            "goose": 595312,
            "faun": 1148058
          },
          "ratios": {
            "dew": 1.4064,
            "dew_cc": 1.5006,
            "c": 1.0,
            "rust": 1.2157,
            "zig": 1.2373,
            "goose": 1.1222,
            "faun": 2.1641
          }
        },
        {
          "name": "suffix_array",
          "variant": "optimized",
          "ns": {
            "dew": 510358,
            "dew_cc": 555675,
            "c": 413176,
            "rust": 408334,
            "zig": 422297,
            "goose": 434887,
            "faun": 1051602
          },
          "ratios": {
            "dew": 1.2352,
            "dew_cc": 1.3449,
            "c": 1.0,
            "rust": 0.9749,
            "zig": 1.0083,
            "goose": 1.0383,
            "faun": 2.5108
          }
        },
        {
          "name": "regex_nfa",
          "variant": "idiomatic",
          "ns": {
            "dew": 5703461,
            "dew_cc": 3180167,
            "c": 3302139,
            "rust": 3397553,
            "zig": 2425508,
            "goose": 2875973,
            "faun": 7143856
          },
          "ratios": {
            "dew": 1.7272,
            "dew_cc": 0.9631,
            "c": 1.0,
            "rust": 1.0127,
            "zig": 0.723,
            "goose": 0.8573,
            "faun": 2.1294
          }
        },
        {
          "name": "regex_nfa",
          "variant": "optimized",
          "ns": {
            "dew": 508545,
            "dew_cc": 486295,
            "c": 516284,
            "rust": 520081,
            "zig": 502462,
            "goose": 461019,
            "faun": 599952
          },
          "ratios": {
            "dew": 0.985,
            "dew_cc": 0.9419,
            "c": 1.0,
            "rust": 0.9897,
            "zig": 0.9562,
            "goose": 0.8773,
            "faun": 1.1417
          }
        },
        {
          "name": "sat_dpll",
          "variant": "idiomatic",
          "ns": {
            "dew": 5774364,
            "dew_cc": 5851013,
            "c": 5750580,
            "rust": 5651903,
            "zig": 5876189,
            "goose": 5423434,
            "faun": 8888709
          },
          "ratios": {
            "dew": 1.0041,
            "dew_cc": 1.0175,
            "c": 1.0,
            "rust": 0.9625,
            "zig": 1.0007,
            "goose": 0.9236,
            "faun": 1.5137
          }
        },
        {
          "name": "sat_dpll",
          "variant": "optimized",
          "ns": {
            "dew": 1214507,
            "dew_cc": 1127812,
            "c": 1008525,
            "rust": 995940,
            "zig": 950203,
            "goose": 1055479,
            "faun": 1600442
          },
          "ratios": {
            "dew": 1.2042,
            "dew_cc": 1.1183,
            "c": 1.0,
            "rust": 0.9816,
            "zig": 0.9365,
            "goose": 1.0403,
            "faun": 1.5774
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.2115,
          "dew_cc": 1.158,
          "c": 1.0,
          "rust": 1.009,
          "zig": 0.989,
          "goose": 0.9681,
          "faun": 1.8183
        },
        "idiomatic": {
          "dew": 1.3117,
          "dew_cc": 1.1601,
          "c": 1.0,
          "rust": 1.0308,
          "zig": 1.0214,
          "goose": 0.9596,
          "faun": 1.9265
        },
        "optimized": {
          "dew": 1.119,
          "dew_cc": 1.1559,
          "c": 1.0,
          "rust": 0.9877,
          "zig": 0.9576,
          "goose": 0.9767,
          "faun": 1.7162
        }
      },
      "buildMs": {
        "dew": 19.5,
        "dew_cc": 26.7,
        "c": 286.5,
        "rust": 2055.9,
        "zig": 660.5,
        "goose": 773.7,
        "faun": 274.6
      },
      "binKiB": {
        "dew": 222.3,
        "dew_cc": 120.2,
        "c": 38.2,
        "rust": 1988.1,
        "zig": 1166.8,
        "goose": 107.3,
        "faun": 114.5
      }
    },
    {
      "id": "14_image_halide",
      "name": "Image Pipelines",
      "cases": [
        {
          "name": "bilateral_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 760784,
            "dew_cc": 822026,
            "c": 574405,
            "rust": 652762,
            "zig": 647844,
            "goose": 999031,
            "faun": 1990500
          },
          "ratios": {
            "dew": 1.3245,
            "dew_cc": 1.4311,
            "c": 1.0,
            "rust": 1.1255,
            "zig": 1.1171,
            "goose": 1.7226,
            "faun": 3.4321
          }
        },
        {
          "name": "bilateral_grid",
          "variant": "optimized",
          "ns": {
            "dew": 823259,
            "dew_cc": 769415,
            "c": 398982,
            "rust": 429962,
            "zig": 713092,
            "goose": 668522,
            "faun": 1539895
          },
          "ratios": {
            "dew": 2.0634,
            "dew_cc": 1.9284,
            "c": 1.0,
            "rust": 1.0719,
            "zig": 1.7777,
            "goose": 1.6666,
            "faun": 3.8388
          }
        },
        {
          "name": "camera_pipe",
          "variant": "idiomatic",
          "ns": {
            "dew": 3131959,
            "dew_cc": 2976758,
            "c": 2211420,
            "rust": 1499293,
            "zig": 1986788,
            "goose": 1941327,
            "faun": 5765484
          },
          "ratios": {
            "dew": 1.4163,
            "dew_cc": 1.3461,
            "c": 1.0,
            "rust": 0.705,
            "zig": 0.9343,
            "goose": 0.9129,
            "faun": 2.7111
          }
        },
        {
          "name": "camera_pipe",
          "variant": "optimized",
          "ns": {
            "dew": 1873314,
            "dew_cc": 1735151,
            "c": 880643,
            "rust": 868299,
            "zig": 1663778,
            "goose": 1653802,
            "faun": 5006575
          },
          "ratios": {
            "dew": 2.1272,
            "dew_cc": 1.9703,
            "c": 1.0,
            "rust": 0.9866,
            "zig": 1.8904,
            "goose": 1.8791,
            "faun": 5.6886
          }
        },
        {
          "name": "nl_means",
          "variant": "idiomatic",
          "ns": {
            "dew": 1285407,
            "dew_cc": 1202657,
            "c": 722662,
            "rust": 1889235,
            "zig": 2223076,
            "goose": 2347515,
            "faun": 5296489
          },
          "ratios": {
            "dew": 1.7787,
            "dew_cc": 1.6642,
            "c": 1.0,
            "rust": 2.6722,
            "zig": 3.1444,
            "goose": 3.3204,
            "faun": 7.4916
          }
        },
        {
          "name": "nl_means",
          "variant": "optimized",
          "ns": {
            "dew": 730195,
            "dew_cc": 691664,
            "c": 565239,
            "rust": 557030,
            "zig": 571382,
            "goose": 1408178,
            "faun": 1502386
          },
          "ratios": {
            "dew": 1.2918,
            "dew_cc": 1.2237,
            "c": 1.0,
            "rust": 0.9892,
            "zig": 1.0147,
            "goose": 2.5006,
            "faun": 2.6679
          }
        },
        {
          "name": "jacobi_2d",
          "variant": "idiomatic",
          "ns": {
            "dew": 1013457,
            "dew_cc": 1100088,
            "c": 1212001,
            "rust": 1268970,
            "zig": 2548426,
            "goose": 2322273,
            "faun": 4182725
          },
          "ratios": {
            "dew": 0.8362,
            "dew_cc": 0.9077,
            "c": 1.0,
            "rust": 1.0381,
            "zig": 2.0849,
            "goose": 1.8998,
            "faun": 3.4219
          }
        },
        {
          "name": "jacobi_2d",
          "variant": "optimized",
          "ns": {
            "dew": 959371,
            "dew_cc": 1195122,
            "c": 915722,
            "rust": 908922,
            "zig": 884451,
            "goose": 2253675,
            "faun": 3224932
          },
          "ratios": {
            "dew": 1.0477,
            "dew_cc": 1.3051,
            "c": 1.0,
            "rust": 0.9881,
            "zig": 0.9615,
            "goose": 2.45,
            "faun": 3.5059
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.4205,
          "dew_cc": 1.4318,
          "c": 1.0,
          "rust": 1.1082,
          "zig": 1.4752,
          "goose": 1.9272,
          "faun": 3.8545
        },
        "idiomatic": {
          "dew": 1.2924,
          "dew_cc": 1.3061,
          "c": 1.0,
          "rust": 1.218,
          "zig": 1.6173,
          "goose": 1.7747,
          "faun": 3.9299
        },
        "optimized": {
          "dew": 1.5612,
          "dew_cc": 1.5695,
          "c": 1.0,
          "rust": 1.0083,
          "zig": 1.3456,
          "goose": 2.0929,
          "faun": 3.7804
        }
      },
      "buildMs": {
        "dew": 22.4,
        "dew_cc": 35.5,
        "c": 805.8,
        "rust": 2449.8,
        "zig": 753.1,
        "goose": 843.3,
        "faun": 392.9
      },
      "binKiB": {
        "dew": 242.3,
        "dew_cc": 135.8,
        "c": 102.1,
        "rust": 2005.2,
        "zig": 1188.5,
        "goose": 111.9,
        "faun": 110.0
      }
    },
    {
      "id": "15_crypto_combinatorics",
      "name": "BLAKE3 & Comb.",
      "cases": [
        {
          "name": "blake3",
          "variant": "idiomatic",
          "ns": {
            "dew": 624676,
            "dew_cc": 393352,
            "c": 293099,
            "rust": 324500,
            "zig": 319768,
            "goose": 544123,
            "faun": 1204206
          },
          "ratios": {
            "dew": 2.1313,
            "dew_cc": 1.342,
            "c": 1.0,
            "rust": 1.117,
            "zig": 1.1007,
            "goose": 1.873,
            "faun": 4.1451
          }
        },
        {
          "name": "blake3",
          "variant": "optimized",
          "ns": {
            "dew": 106630,
            "dew_cc": 115982,
            "c": 72558,
            "rust": 74484,
            "zig": 67127,
            "goose": 294206,
            "faun": 1123265
          },
          "ratios": {
            "dew": 1.4696,
            "dew_cc": 1.5985,
            "c": 1.0,
            "rust": 1.0258,
            "zig": 0.9245,
            "goose": 4.0519,
            "faun": 15.4698
          }
        },
        {
          "name": "bedcov",
          "variant": "idiomatic",
          "ns": {
            "dew": 7280073,
            "dew_cc": 5936980,
            "c": 4107901,
            "rust": 4257105,
            "zig": 4264239,
            "goose": 3879851,
            "faun": 5625837
          },
          "ratios": {
            "dew": 1.7722,
            "dew_cc": 1.4453,
            "c": 1.0,
            "rust": 1.0299,
            "zig": 1.0316,
            "goose": 0.9386,
            "faun": 1.361
          }
        },
        {
          "name": "bedcov",
          "variant": "optimized",
          "ns": {
            "dew": 4134972,
            "dew_cc": 4607350,
            "c": 3495477,
            "rust": 3486678,
            "zig": 3495379,
            "goose": 3135972,
            "faun": 5495152
          },
          "ratios": {
            "dew": 1.1829,
            "dew_cc": 1.3181,
            "c": 1.0,
            "rust": 0.9784,
            "zig": 0.9808,
            "goose": 0.88,
            "faun": 1.542
          }
        },
        {
          "name": "gorilla",
          "variant": "idiomatic",
          "ns": {
            "dew": 1364742,
            "dew_cc": 1484834,
            "c": 1254280,
            "rust": 1347606,
            "zig": 1509982,
            "goose": 996885,
            "faun": 2634336
          },
          "ratios": {
            "dew": 1.0881,
            "dew_cc": 1.1838,
            "c": 1.0,
            "rust": 1.0501,
            "zig": 1.1766,
            "goose": 0.7768,
            "faun": 2.0527
          }
        },
        {
          "name": "gorilla",
          "variant": "optimized",
          "ns": {
            "dew": 1050458,
            "dew_cc": 1040889,
            "c": 826360,
            "rust": 874936,
            "zig": 793446,
            "goose": 888414,
            "faun": 1941692
          },
          "ratios": {
            "dew": 1.2712,
            "dew_cc": 1.2596,
            "c": 1.0,
            "rust": 1.0408,
            "zig": 0.9439,
            "goose": 1.0569,
            "faun": 2.3099
          }
        },
        {
          "name": "fannkuch_redux",
          "variant": "idiomatic",
          "ns": {
            "dew": 1333877,
            "dew_cc": 1356598,
            "c": 1434848,
            "rust": 1245562,
            "zig": 1515357,
            "goose": 1300425,
            "faun": 1743435
          },
          "ratios": {
            "dew": 0.9296,
            "dew_cc": 0.9455,
            "c": 1.0,
            "rust": 0.8588,
            "zig": 1.0449,
            "goose": 0.8967,
            "faun": 1.2021
          }
        },
        {
          "name": "fannkuch_redux",
          "variant": "optimized",
          "ns": {
            "dew": 877233,
            "dew_cc": 840244,
            "c": 881568,
            "rust": 855037,
            "zig": 805083,
            "goose": 827565,
            "faun": 859607
          },
          "ratios": {
            "dew": 0.9951,
            "dew_cc": 0.9531,
            "c": 1.0,
            "rust": 0.9722,
            "zig": 0.9154,
            "goose": 0.941,
            "faun": 0.9774
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.3048,
          "dew_cc": 1.2373,
          "c": 1.0,
          "rust": 1.0065,
          "zig": 1.0113,
          "goose": 1.2015,
          "faun": 2.2875
        },
        "idiomatic": {
          "dew": 1.3981,
          "dew_cc": 1.2138,
          "c": 1.0,
          "rust": 1.0092,
          "zig": 1.087,
          "goose": 1.0519,
          "faun": 1.9316
        },
        "optimized": {
          "dew": 1.2177,
          "dew_cc": 1.2611,
          "c": 1.0,
          "rust": 1.0039,
          "zig": 0.9408,
          "goose": 1.3723,
          "faun": 2.709
        }
      },
      "buildMs": {
        "dew": 20.4,
        "dew_cc": 36.2,
        "c": 458.9,
        "rust": 2352.4,
        "zig": 1039.3,
        "goose": 981.1,
        "faun": 351.0
      },
      "binKiB": {
        "dew": 234.3,
        "dew_cc": 136.0,
        "c": 37.7,
        "rust": 1982.4,
        "zig": 1292.9,
        "goose": 115.3,
        "faun": 105.4
      }
    },
    {
      "id": "16_runtime_dispatch",
      "name": "Runtime & Solvers",
      "cases": [
        {
          "name": "richards",
          "variant": "idiomatic",
          "ns": {
            "dew": 1194759,
            "dew_cc": 1020766,
            "c": 769216,
            "rust": 1250452,
            "zig": 802622,
            "goose": 856540,
            "faun": 4148355
          },
          "ratios": {
            "dew": 1.5532,
            "dew_cc": 1.327,
            "c": 1.0,
            "rust": 1.6281,
            "zig": 1.045,
            "goose": 1.1152,
            "faun": 5.4012
          }
        },
        {
          "name": "richards",
          "variant": "optimized",
          "ns": {
            "dew": 1218243,
            "dew_cc": 933662,
            "c": 694188,
            "rust": 633043,
            "zig": 582725,
            "goose": 729017,
            "faun": 1234182
          },
          "ratios": {
            "dew": 1.7549,
            "dew_cc": 1.345,
            "c": 1.0,
            "rust": 0.8538,
            "zig": 0.7859,
            "goose": 0.9833,
            "faun": 1.6646
          }
        },
        {
          "name": "havlak",
          "variant": "idiomatic",
          "ns": {
            "dew": 1208025,
            "dew_cc": 912889,
            "c": 793953,
            "rust": 984354,
            "zig": 1000232,
            "goose": 356158,
            "faun": 1367287
          },
          "ratios": {
            "dew": 1.5215,
            "dew_cc": 1.1498,
            "c": 1.0,
            "rust": 1.2392,
            "zig": 1.2592,
            "goose": 0.4484,
            "faun": 1.7213
          }
        },
        {
          "name": "havlak",
          "variant": "optimized",
          "ns": {
            "dew": 570603,
            "dew_cc": 525549,
            "c": 368591,
            "rust": 338125,
            "zig": 380496,
            "goose": 375786,
            "faun": 1187067
          },
          "ratios": {
            "dew": 1.5481,
            "dew_cc": 1.4258,
            "c": 1.0,
            "rust": 0.9152,
            "zig": 1.0299,
            "goose": 1.0171,
            "faun": 3.2129
          }
        },
        {
          "name": "conjugate_gradient",
          "variant": "idiomatic",
          "ns": {
            "dew": 1732998,
            "dew_cc": 1816151,
            "c": 1341013,
            "rust": 1732051,
            "zig": 1532966,
            "goose": 2144005,
            "faun": 3357751
          },
          "ratios": {
            "dew": 1.2923,
            "dew_cc": 1.3543,
            "c": 1.0,
            "rust": 1.3012,
            "zig": 1.1517,
            "goose": 1.6107,
            "faun": 2.5225
          }
        },
        {
          "name": "conjugate_gradient",
          "variant": "optimized",
          "ns": {
            "dew": 1288332,
            "dew_cc": 1031756,
            "c": 952454,
            "rust": 966044,
            "zig": 942803,
            "goose": 1278996,
            "faun": 3120703
          },
          "ratios": {
            "dew": 1.3526,
            "dew_cc": 1.0833,
            "c": 1.0,
            "rust": 1.0385,
            "zig": 1.0135,
            "goose": 1.3749,
            "faun": 3.3547
          }
        },
        {
          "name": "factor_rho",
          "variant": "idiomatic",
          "ns": {
            "dew": 3294873,
            "dew_cc": 3337137,
            "c": 2949947,
            "rust": 3097054,
            "zig": 3002750,
            "goose": 3369430,
            "faun": 3113014
          },
          "ratios": {
            "dew": 1.1169,
            "dew_cc": 1.1313,
            "c": 1.0,
            "rust": 1.0448,
            "zig": 1.013,
            "goose": 1.1367,
            "faun": 1.0502
          }
        },
        {
          "name": "factor_rho",
          "variant": "optimized",
          "ns": {
            "dew": 1081236,
            "dew_cc": 1247396,
            "c": 1083422,
            "rust": 1132983,
            "zig": 1092372,
            "goose": 1553044,
            "faun": 1460152
          },
          "ratios": {
            "dew": 0.998,
            "dew_cc": 1.1513,
            "c": 1.0,
            "rust": 1.0422,
            "zig": 1.0049,
            "goose": 1.4287,
            "faun": 1.3432
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.3714,
          "dew_cc": 1.24,
          "c": 1.0,
          "rust": 1.1109,
          "zig": 1.0299,
          "goose": 1.0761,
          "faun": 2.2217
        },
        "idiomatic": {
          "dew": 1.359,
          "dew_cc": 1.2365,
          "c": 1.0,
          "rust": 1.2869,
          "zig": 1.1131,
          "goose": 0.9782,
          "faun": 2.2277
        },
        "optimized": {
          "dew": 1.3838,
          "dew_cc": 1.2436,
          "c": 1.0,
          "rust": 0.959,
          "zig": 0.9529,
          "goose": 1.1839,
          "faun": 2.2156
        }
      },
      "buildMs": {
        "dew": 21.0,
        "dew_cc": 35.8,
        "c": 462.2,
        "rust": 2466.5,
        "zig": 995.8,
        "goose": 1067.0,
        "faun": 329.4
      },
      "binKiB": {
        "dew": 278.3,
        "dew_cc": 140.3,
        "c": 42.5,
        "rust": 2002.7,
        "zig": 1309.3,
        "goose": 123.7,
        "faun": 110.0
      }
    }
  ]
};

// Generated from Wave C33 macOS AArch64 results (131 cases, 16 suites, Apple M1 macOS 27.3 arm64).
export const BENCHMARKS_AARCH64: BenchmarkDataset = {
  "cpu": "Apple M1 (macOS 27.3 arm64)",
  "resultsFile": "RESULTS_MACOS_AARCH64.md",
  "totalCases": 131,
  "idiomaticCases": 67,
  "optimizedCases": 64,
  "summary": {
    "all": {
      "dew": 0.9339,
      "dew_cc": 1.0587,
      "c": 1.0,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    },
    "idiomatic": {
      "dew": 1.0039,
      "dew_cc": 1.004,
      "c": 1.0,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    },
    "optimized": {
      "dew": 0.8659,
      "dew_cc": 1.1192,
      "c": 1.0,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    }
  },
  "buildSummary": {
    "medianCompileMs": {
      "dew": 376.3,
      "dew_cc": 387.9,
      "c": 18.0,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    },
    "medianBinKiB": {
      "dew": 485.1,
      "dew_cc": 510.9,
      "c": 66.7,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    },
    "selfHost": [
      {
        "target": "x86_64 rel",
        "time": "1701.8 ms",
        "rss": "27.3 MiB"
      },
      {
        "target": "x86_64 dbg",
        "time": "500.0 ms",
        "rss": "19.3 MiB"
      },
      {
        "target": "aarch64",
        "time": "985.4 ms",
        "rss": "22.0 MiB"
      },
      {
        "target": "riscv64",
        "time": "1032.5 ms",
        "rss": "21.4 MiB"
      },
      {
        "target": "wasm32",
        "time": "999.7 ms",
        "rss": "18.4 MiB"
      }
    ]
  },
  "suites": [
    {
      "id": "01_float_sci",
      "name": "Float & Sci",
      "cases": [
        {
          "name": "nbody",
          "variant": "idiomatic",
          "ns": {
            "dew": 2524333,
            "dew_cc": 2567666,
            "c": 2404500,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0498,
            "dew_cc": 1.0679,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nbody",
          "variant": "optimized",
          "ns": {
            "dew": 2228833,
            "dew_cc": 2577200,
            "c": 2375333,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9383,
            "dew_cc": 1.085,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "mandelbrot",
          "variant": "idiomatic",
          "ns": {
            "dew": 6821500,
            "dew_cc": 6825500,
            "c": 12971000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5259,
            "dew_cc": 0.5262,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "mandelbrot",
          "variant": "optimized",
          "ns": {
            "dew": 769777,
            "dew_cc": 1119384,
            "c": 1006000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7652,
            "dew_cc": 1.1127,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "matmul",
          "variant": "idiomatic",
          "ns": {
            "dew": 784368,
            "dew_cc": 784722,
            "c": 1559777,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5029,
            "dew_cc": 0.5031,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "matmul",
          "variant": "optimized",
          "ns": {
            "dew": 331318,
            "dew_cc": 785052,
            "c": 1560000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.2124,
            "dew_cc": 0.5032,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "spectral_norm",
          "variant": "idiomatic",
          "ns": {
            "dew": 7400000,
            "dew_cc": 7648000,
            "c": 7217000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0254,
            "dew_cc": 1.0597,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "spectral_norm",
          "variant": "optimized",
          "ns": {
            "dew": 2332600,
            "dew_cc": 7648000,
            "c": 7217500,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.3232,
            "dew_cc": 1.0596,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "idiomatic",
          "ns": {
            "dew": 458000,
            "dew_cc": 498857,
            "c": 483566,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9471,
            "dew_cc": 1.0316,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "optimized",
          "ns": {
            "dew": 398888,
            "dew_cc": 498931,
            "c": 483566,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8249,
            "dew_cc": 1.0318,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6368,
          "dew_cc": 0.8536,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 0.7694,
          "dew_cc": 0.7907,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.527,
          "dew_cc": 0.9214,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 637.2,
        "dew_cc": 441.5,
        "c": 17.8,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 485.0,
        "dew_cc": 585.4,
        "c": 50.1,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "02_int_crypto",
      "name": "Int & Crypto",
      "cases": [
        {
          "name": "sieve",
          "variant": "idiomatic",
          "ns": {
            "dew": 753100,
            "dew_cc": 752153,
            "c": 1033666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7286,
            "dew_cc": 0.7277,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sieve",
          "variant": "optimized",
          "ns": {
            "dew": 233933,
            "dew_cc": 166891,
            "c": 227745,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0272,
            "dew_cc": 0.7328,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sha256",
          "variant": "idiomatic",
          "ns": {
            "dew": 1074846,
            "dew_cc": 1187500,
            "c": 1192833,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9011,
            "dew_cc": 0.9955,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sha256",
          "variant": "optimized",
          "ns": {
            "dew": 1021500,
            "dew_cc": 940600,
            "c": 734300,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3911,
            "dew_cc": 1.2809,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "chacha20",
          "variant": "idiomatic",
          "ns": {
            "dew": 2017857,
            "dew_cc": 1862000,
            "c": 1591444,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2679,
            "dew_cc": 1.17,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "chacha20",
          "variant": "optimized",
          "ns": {
            "dew": 1820000,
            "dew_cc": 1905125,
            "c": 1591777,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1434,
            "dew_cc": 1.1969,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fft",
          "variant": "idiomatic",
          "ns": {
            "dew": 165136,
            "dew_cc": 166157,
            "c": 136069,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2136,
            "dew_cc": 1.2211,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fft",
          "variant": "optimized",
          "ns": {
            "dew": 71945,
            "dew_cc": 96159,
            "c": 77717,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9257,
            "dew_cc": 1.2373,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0544,
          "dew_cc": 1.0465,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.0025,
          "dew_cc": 1.0086,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.109,
          "dew_cc": 1.0858,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 374.7,
        "dew_cc": 418.7,
        "c": 15.9,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 468.7,
        "dew_cc": 585.3,
        "c": 66.4,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "03_parsing_codecs",
      "name": "Parsing & Codecs",
      "cases": [
        {
          "name": "json_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 160926,
            "dew_cc": 172426,
            "c": 149125,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0791,
            "dew_cc": 1.1563,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "json_parse",
          "variant": "optimized",
          "ns": {
            "dew": 140213,
            "dew_cc": 171952,
            "c": 149132,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9402,
            "dew_cc": 1.153,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "csv_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 726000,
            "dew_cc": 516464,
            "c": 456687,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.5897,
            "dew_cc": 1.1309,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "csv_parse",
          "variant": "optimized",
          "ns": {
            "dew": 629521,
            "dew_cc": 516821,
            "c": 456593,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3787,
            "dew_cc": 1.1319,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "base64",
          "variant": "idiomatic",
          "ns": {
            "dew": 308916,
            "dew_cc": 317317,
            "c": 266382,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1597,
            "dew_cc": 1.1912,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "base64",
          "variant": "optimized",
          "ns": {
            "dew": 240131,
            "dew_cc": 269888,
            "c": 236000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0175,
            "dew_cc": 1.1436,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "lz_compress",
          "variant": "idiomatic",
          "ns": {
            "dew": 364225,
            "dew_cc": 360945,
            "c": 301674,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2073,
            "dew_cc": 1.1965,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "lz_compress",
          "variant": "optimized",
          "ns": {
            "dew": 309717,
            "dew_cc": 267129,
            "c": 243779,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2705,
            "dew_cc": 1.0958,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "expr_eval",
          "variant": "idiomatic",
          "ns": {
            "dew": 571520,
            "dew_cc": 484866,
            "c": 454281,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2581,
            "dew_cc": 1.0673,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "expr_eval",
          "variant": "optimized",
          "ns": {
            "dew": 455406,
            "dew_cc": 486466,
            "c": 375769,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2119,
            "dew_cc": 1.2946,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.1989,
          "dew_cc": 1.1546,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.2475,
          "dew_cc": 1.1475,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.1522,
          "dew_cc": 1.1619,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 377.9,
        "dew_cc": 387.4,
        "c": 16.5,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 485.2,
        "dew_cc": 510.2,
        "c": 67.3,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "04_sorting_search",
      "name": "Sorting & Search",
      "cases": [
        {
          "name": "sort_u64",
          "variant": "idiomatic",
          "ns": {
            "dew": 1161750,
            "dew_cc": 4726500,
            "c": 4404500,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.2638,
            "dew_cc": 1.0731,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sort_u64",
          "variant": "optimized",
          "ns": {
            "dew": 1108833,
            "dew_cc": 695047,
            "c": 554416,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.0,
            "dew_cc": 1.2537,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sort_u32",
          "variant": "idiomatic",
          "ns": {
            "dew": 997500,
            "dew_cc": 4727000,
            "c": 4406000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.2264,
            "dew_cc": 1.0729,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sort_u32",
          "variant": "optimized",
          "ns": {
            "dew": 764210,
            "dew_cc": 350189,
            "c": 370314,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.0637,
            "dew_cc": 0.9457,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "binary_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 8239000,
            "dew_cc": 9042000,
            "c": 7852000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0493,
            "dew_cc": 1.1516,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "binary_search",
          "variant": "optimized",
          "ns": {
            "dew": 866812,
            "dew_cc": 1632222,
            "c": 1597666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5425,
            "dew_cc": 1.0216,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "string_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 2483000,
            "dew_cc": 2476666,
            "c": 3307750,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7507,
            "dew_cc": 0.7487,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "string_search",
          "variant": "optimized",
          "ns": {
            "dew": 1397777,
            "dew_cc": 2477500,
            "c": 3306250,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4228,
            "dew_cc": 0.7493,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6778,
          "dew_cc": 0.987,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 0.4657,
          "dew_cc": 0.9982,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.9864,
          "dew_cc": 0.976,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 427.3,
        "dew_cc": 381.4,
        "c": 19.1,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 583.1,
        "dew_cc": 510.2,
        "c": 51.1,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "05_graphs",
      "name": "Graphs",
      "cases": [
        {
          "name": "dijkstra",
          "variant": "idiomatic",
          "ns": {
            "dew": 790583,
            "dew_cc": 1029555,
            "c": 616428,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2825,
            "dew_cc": 1.6702,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "dijkstra",
          "variant": "optimized",
          "ns": {
            "dew": 250384,
            "dew_cc": 671550,
            "c": 419838,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5964,
            "dew_cc": 1.5995,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "idiomatic",
          "ns": {
            "dew": 952666,
            "dew_cc": 2920000,
            "c": 2660800,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.358,
            "dew_cc": 1.0974,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "optimized",
          "ns": {
            "dew": 314666,
            "dew_cc": 340027,
            "c": 245521,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2816,
            "dew_cc": 1.3849,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "idiomatic",
          "ns": {
            "dew": 628045,
            "dew_cc": 604285,
            "c": 415464,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.5117,
            "dew_cc": 1.4545,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "optimized",
          "ns": {
            "dew": 383400,
            "dew_cc": 429300,
            "c": 319105,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2015,
            "dew_cc": 1.3453,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9277,
          "dew_cc": 1.4126,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 0.8854,
          "dew_cc": 1.3866,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.972,
          "dew_cc": 1.439,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 403.9,
        "dew_cc": 382.2,
        "c": 20.3,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 533.8,
        "dew_cc": 509.9,
        "c": 50.9,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "06_stdlib_collections",
      "name": "Stdlib",
      "cases": [
        {
          "name": "hashmap_u64",
          "variant": "idiomatic",
          "ns": {
            "dew": 3295666,
            "dew_cc": 3530000,
            "c": 2195000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.5014,
            "dew_cc": 1.6082,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hashmap_u64",
          "variant": "optimized",
          "ns": {
            "dew": 2552400,
            "dew_cc": 1320888,
            "c": 1191800,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.1416,
            "dew_cc": 1.1083,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hashmap_str",
          "variant": "idiomatic",
          "ns": {
            "dew": 740684,
            "dew_cc": 779388,
            "c": 413000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.7934,
            "dew_cc": 1.8871,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hashmap_str",
          "variant": "optimized",
          "ns": {
            "dew": 177694,
            "dew_cc": 211825,
            "c": 193676,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9175,
            "dew_cc": 1.0937,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "btree_ordered",
          "variant": "stdlib",
          "ns": {
            "dew": 5634000,
            "dew_cc": 6053000,
            "c": 4231666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3314,
            "dew_cc": 1.4304,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bitset_ops",
          "variant": "idiomatic",
          "ns": {
            "dew": 1092384,
            "dew_cc": 1088307,
            "c": 2097857,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5207,
            "dew_cc": 0.5188,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bitset_ops",
          "variant": "optimized",
          "ns": {
            "dew": 6769,
            "dew_cc": 757500,
            "c": 662000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.0102,
            "dew_cc": 1.1443,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "lru_cache",
          "variant": "stdlib",
          "ns": {
            "dew": 1417666,
            "dew_cc": 918933,
            "c": 527400,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.688,
            "dew_cc": 1.7424,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fenwick_tree",
          "variant": "stdlib",
          "ns": {
            "dew": 3860666,
            "dew_cc": 3429000,
            "c": 2408000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6033,
            "dew_cc": 1.424,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8165,
          "dew_cc": 1.2555,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.4155,
          "dew_cc": 1.3321,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.2716,
          "dew_cc": 1.1152,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 383.6,
        "dew_cc": 390.1,
        "c": 17.2,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 501.7,
        "dew_cc": 526.4,
        "c": 67.6,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "07_numerical_linalg",
      "name": "Linear Algebra",
      "cases": [
        {
          "name": "lu_solve",
          "variant": "idiomatic",
          "ns": {
            "dew": 211205,
            "dew_cc": 214631,
            "c": 136044,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.5525,
            "dew_cc": 1.5777,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "lu_solve",
          "variant": "optimized",
          "ns": {
            "dew": 246372,
            "dew_cc": 177794,
            "c": 191138,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.289,
            "dew_cc": 0.9302,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "idiomatic",
          "ns": {
            "dew": 271072,
            "dew_cc": 277357,
            "c": 264170,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0261,
            "dew_cc": 1.0499,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "optimized",
          "ns": {
            "dew": 203030,
            "dew_cc": 237020,
            "c": 169564,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1974,
            "dew_cc": 1.3978,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "prefix_hist",
          "variant": "idiomatic",
          "ns": {
            "dew": 166861,
            "dew_cc": 401514,
            "c": 469093,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.3557,
            "dew_cc": 0.8559,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "prefix_hist",
          "variant": "optimized",
          "ns": {
            "dew": 116600,
            "dew_cc": 135704,
            "c": 120181,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9702,
            "dew_cc": 1.1292,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "idiomatic",
          "ns": {
            "dew": 4467666,
            "dew_cc": 4729666,
            "c": 4273000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0456,
            "dew_cc": 1.1069,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "optimized",
          "ns": {
            "dew": 2124285,
            "dew_cc": 4730666,
            "c": 4271000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4974,
            "dew_cc": 1.1076,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9028,
          "dew_cc": 1.1242,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 0.8773,
          "dew_cc": 1.1192,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.929,
          "dew_cc": 1.1293,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 366.8,
        "dew_cc": 409.4,
        "c": 18.6,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 468.6,
        "dew_cc": 585.4,
        "c": 66.9,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "08_codecs_hashing",
      "name": "Hashing & UTF-8",
      "cases": [
        {
          "name": "crc32",
          "variant": "idiomatic",
          "ns": {
            "dew": 2510000,
            "dew_cc": 2318000,
            "c": 2620666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9578,
            "dew_cc": 0.8845,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "crc32",
          "variant": "optimized",
          "ns": {
            "dew": 335000,
            "dew_cc": 485066,
            "c": 321355,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0425,
            "dew_cc": 1.5094,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "xxhash64",
          "variant": "idiomatic",
          "ns": {
            "dew": 71760,
            "dew_cc": 71795,
            "c": 71745,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0002,
            "dew_cc": 1.0007,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "xxhash64",
          "variant": "optimized",
          "ns": {
            "dew": 71840,
            "dew_cc": 73796,
            "c": 71650,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0027,
            "dew_cc": 1.03,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "varint_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 1614777,
            "dew_cc": 1422200,
            "c": 1277909,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2636,
            "dew_cc": 1.1129,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "varint_codec",
          "variant": "optimized",
          "ns": {
            "dew": 1192500,
            "dew_cc": 1293818,
            "c": 935200,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2751,
            "dew_cc": 1.3835,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "utf8_count",
          "variant": "idiomatic",
          "ns": {
            "dew": 308304,
            "dew_cc": 281480,
            "c": 216212,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.4259,
            "dew_cc": 1.3019,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "utf8_count",
          "variant": "optimized",
          "ns": {
            "dew": 147425,
            "dew_cc": 281096,
            "c": 215130,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6853,
            "dew_cc": 1.3066,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0586,
          "dew_cc": 1.1738,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.1462,
          "dew_cc": 1.0642,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.9776,
          "dew_cc": 1.2948,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 362.4,
        "dew_cc": 381.8,
        "c": 18.7,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 452.6,
        "dew_cc": 509.9,
        "c": 50.3,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "09_dp_search",
      "name": "DP & Search",
      "cases": [
        {
          "name": "knapsack_dp",
          "variant": "idiomatic",
          "ns": {
            "dew": 59847,
            "dew_cc": 57430,
            "c": 370962,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.1613,
            "dew_cc": 0.1548,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "knapsack_dp",
          "variant": "optimized",
          "ns": {
            "dew": 175207,
            "dew_cc": 49086,
            "c": 410257,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4271,
            "dew_cc": 0.1196,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "edit_distance",
          "variant": "idiomatic",
          "ns": {
            "dew": 373410,
            "dew_cc": 385973,
            "c": 363650,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0268,
            "dew_cc": 1.0614,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "edit_distance",
          "variant": "optimized",
          "ns": {
            "dew": 17328,
            "dew_cc": 17349,
            "c": 18662,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9285,
            "dew_cc": 0.9296,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "idiomatic",
          "ns": {
            "dew": 43716000,
            "dew_cc": 40652000,
            "c": 33701000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2972,
            "dew_cc": 1.2063,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "optimized",
          "ns": {
            "dew": 2404333,
            "dew_cc": 2693800,
            "c": 2172666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1066,
            "dew_cc": 1.2399,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "astar_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 2035285,
            "dew_cc": 2273500,
            "c": 1503444,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3537,
            "dew_cc": 1.5122,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "astar_grid",
          "variant": "optimized",
          "ns": {
            "dew": 641954,
            "dew_cc": 1339900,
            "c": 951571,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6746,
            "dew_cc": 1.4081,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.736,
          "dew_cc": 0.7008,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 0.7344,
          "dew_cc": 0.7399,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.7376,
          "dew_cc": 0.6638,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 356.4,
        "dew_cc": 380.7,
        "c": 19.6,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 452.6,
        "dew_cc": 510.0,
        "c": 51.2,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "10_text_encoding",
      "name": "Text & Routing",
      "cases": [
        {
          "name": "huffman_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 3400000,
            "dew_cc": 3260000,
            "c": 3017333,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1268,
            "dew_cc": 1.0804,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "huffman_codec",
          "variant": "optimized",
          "ns": {
            "dew": 521666,
            "dew_cc": 617086,
            "c": 578000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9025,
            "dew_cc": 1.0676,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hex_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 2122000,
            "dew_cc": 211205,
            "c": 1299444,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.633,
            "dew_cc": 0.1625,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hex_codec",
          "variant": "optimized",
          "ns": {
            "dew": 197117,
            "dew_cc": 212101,
            "c": 336477,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5858,
            "dew_cc": 0.6304,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "glob_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 60666000,
            "dew_cc": 68620000,
            "c": 83961000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7225,
            "dew_cc": 0.8173,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "glob_match",
          "variant": "optimized",
          "ns": {
            "dew": 383166,
            "dew_cc": 2340333,
            "c": 1409888,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.2718,
            "dew_cc": 1.6599,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 6021500,
            "dew_cc": 5490500,
            "c": 3127250,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.9255,
            "dew_cc": 1.7557,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "optimized",
          "ns": {
            "dew": 252604,
            "dew_cc": 299307,
            "c": 251642,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0038,
            "dew_cc": 1.1894,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8829,
          "dew_cc": 0.8721,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.2649,
          "dew_cc": 0.7085,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.6163,
          "dew_cc": 1.0736,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 371.2,
        "dew_cc": 388.4,
        "c": 18.4,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 485.1,
        "dew_cc": 510.9,
        "c": 51.9,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "11_geometry_spatial",
      "name": "Geometry",
      "cases": [
        {
          "name": "convex_hull",
          "variant": "idiomatic",
          "ns": {
            "dew": 1854400,
            "dew_cc": 4132000,
            "c": 3853500,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4812,
            "dew_cc": 1.0723,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "convex_hull",
          "variant": "optimized",
          "ns": {
            "dew": 123431,
            "dew_cc": 300583,
            "c": 209720,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5886,
            "dew_cc": 1.4333,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "idiomatic",
          "ns": {
            "dew": 511607,
            "dew_cc": 503793,
            "c": 2544800,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.201,
            "dew_cc": 0.198,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "optimized",
          "ns": {
            "dew": 29690,
            "dew_cc": 43168,
            "c": 28768,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.032,
            "dew_cc": 1.5006,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "idiomatic",
          "ns": {
            "dew": 42608000,
            "dew_cc": 43870000,
            "c": 33588000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2685,
            "dew_cc": 1.3061,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "optimized",
          "ns": {
            "dew": 756777,
            "dew_cc": 2043142,
            "c": 1548333,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4888,
            "dew_cc": 1.3196,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "triangle_raster",
          "variant": "idiomatic",
          "ns": {
            "dew": 2348666,
            "dew_cc": 2400666,
            "c": 2039142,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1518,
            "dew_cc": 1.1773,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "triangle_raster",
          "variant": "optimized",
          "ns": {
            "dew": 973857,
            "dew_cc": 2369500,
            "c": 2048142,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4755,
            "dew_cc": 1.1569,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6131,
          "dew_cc": 1.0087,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 0.6131,
          "dew_cc": 0.7559,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.613,
          "dew_cc": 1.3461,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 402.5,
        "dew_cc": 383.5,
        "c": 18.5,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 550.1,
        "dew_cc": 510.8,
        "c": 51.9,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "12_math_sim",
      "name": "Math & Sim",
      "cases": [
        {
          "name": "bigint_mul",
          "variant": "idiomatic",
          "ns": {
            "dew": 1504166,
            "dew_cc": 2218250,
            "c": 3024333,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4974,
            "dew_cc": 0.7335,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bigint_mul",
          "variant": "optimized",
          "ns": {
            "dew": 445757,
            "dew_cc": 456531,
            "c": 569961,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7821,
            "dew_cc": 0.801,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "game_of_life",
          "variant": "idiomatic",
          "ns": {
            "dew": 15692000,
            "dew_cc": 978857,
            "c": 15520000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0111,
            "dew_cc": 0.0631,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "game_of_life",
          "variant": "optimized",
          "ns": {
            "dew": 138689,
            "dew_cc": 139031,
            "c": 264686,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.524,
            "dew_cc": 0.5253,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "idiomatic",
          "ns": {
            "dew": 3441000,
            "dew_cc": 2896800,
            "c": 2598000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3245,
            "dew_cc": 1.115,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "optimized",
          "ns": {
            "dew": 176493,
            "dew_cc": 1231666,
            "c": 955466,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.1847,
            "dew_cc": 1.2891,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bloom_filter",
          "variant": "idiomatic",
          "ns": {
            "dew": 782333,
            "dew_cc": 791444,
            "c": 1532666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5104,
            "dew_cc": 0.5164,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bloom_filter",
          "variant": "optimized",
          "ns": {
            "dew": 780947,
            "dew_cc": 846176,
            "c": 584833,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3353,
            "dew_cc": 1.4469,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6562,
          "dew_cc": 0.6167,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 0.7636,
          "dew_cc": 0.404,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.5638,
          "dew_cc": 0.9412,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 354.4,
        "dew_cc": 381.3,
        "c": 16.8,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 468.7,
        "dew_cc": 510.3,
        "c": 67.5,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "13_automata_sat",
      "name": "Automata & SAT",
      "cases": [
        {
          "name": "aho_corasick",
          "variant": "idiomatic",
          "ns": {
            "dew": 992500,
            "dew_cc": 1138000,
            "c": 1055444,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9404,
            "dew_cc": 1.0782,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "aho_corasick",
          "variant": "optimized",
          "ns": {
            "dew": 327534,
            "dew_cc": 300886,
            "c": 271346,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2071,
            "dew_cc": 1.1089,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "suffix_array",
          "variant": "idiomatic",
          "ns": {
            "dew": 913933,
            "dew_cc": 1020384,
            "c": 622727,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.4676,
            "dew_cc": 1.6386,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "suffix_array",
          "variant": "optimized",
          "ns": {
            "dew": 656772,
            "dew_cc": 769388,
            "c": 501000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3109,
            "dew_cc": 1.5357,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "regex_nfa",
          "variant": "idiomatic",
          "ns": {
            "dew": 8235000,
            "dew_cc": 5194500,
            "c": 3900333,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.1114,
            "dew_cc": 1.3318,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "regex_nfa",
          "variant": "optimized",
          "ns": {
            "dew": 574880,
            "dew_cc": 614217,
            "c": 615666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9338,
            "dew_cc": 0.9976,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sat_dpll",
          "variant": "idiomatic",
          "ns": {
            "dew": 7628000,
            "dew_cc": 7585000,
            "c": 6722000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1348,
            "dew_cc": 1.1284,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sat_dpll",
          "variant": "optimized",
          "ns": {
            "dew": 1435444,
            "dew_cc": 1426555,
            "c": 1197909,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1983,
            "dew_cc": 1.1909,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.2472,
          "dew_cc": 1.2339,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.3485,
          "dew_cc": 1.2765,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.1535,
          "dew_cc": 1.1926,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 364.1,
        "dew_cc": 384.4,
        "c": 17.6,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 484.9,
        "dew_cc": 510.5,
        "c": 67.7,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "14_image_halide",
      "name": "Image Pipelines",
      "cases": [
        {
          "name": "bilateral_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 748818,
            "dew_cc": 877200,
            "c": 429842,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.7421,
            "dew_cc": 2.0407,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bilateral_grid",
          "variant": "optimized",
          "ns": {
            "dew": 742800,
            "dew_cc": 825764,
            "c": 449516,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6524,
            "dew_cc": 1.837,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "camera_pipe",
          "variant": "idiomatic",
          "ns": {
            "dew": 3187750,
            "dew_cc": 2481400,
            "c": 1164500,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.7374,
            "dew_cc": 2.1309,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "camera_pipe",
          "variant": "optimized",
          "ns": {
            "dew": 2023000,
            "dew_cc": 1581111,
            "c": 1147000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.7637,
            "dew_cc": 1.3785,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nl_means",
          "variant": "idiomatic",
          "ns": {
            "dew": 1558777,
            "dew_cc": 1407700,
            "c": 1259454,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2377,
            "dew_cc": 1.1177,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nl_means",
          "variant": "optimized",
          "ns": {
            "dew": 901812,
            "dew_cc": 908437,
            "c": 878062,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.027,
            "dew_cc": 1.0346,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "jacobi_2d",
          "variant": "idiomatic",
          "ns": {
            "dew": 1589444,
            "dew_cc": 1528333,
            "c": 1468000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0827,
            "dew_cc": 1.0411,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "jacobi_2d",
          "variant": "optimized",
          "ns": {
            "dew": 1576555,
            "dew_cc": 1589444,
            "c": 1139666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3833,
            "dew_cc": 1.3947,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.506,
          "dew_cc": 1.44,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.59,
          "dew_cc": 1.4998,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.4265,
          "dew_cc": 1.3826,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 384.8,
        "dew_cc": 410.2,
        "c": 18.2,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 517.1,
        "dew_cc": 602.5,
        "c": 67.8,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "15_crypto_combinatorics",
      "name": "BLAKE3 & Comb.",
      "cases": [
        {
          "name": "blake3",
          "variant": "idiomatic",
          "ns": {
            "dew": 643538,
            "dew_cc": 410826,
            "c": 324035,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.986,
            "dew_cc": 1.2678,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "blake3",
          "variant": "optimized",
          "ns": {
            "dew": 534925,
            "dew_cc": 409777,
            "c": 323888,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6516,
            "dew_cc": 1.2652,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bedcov",
          "variant": "idiomatic",
          "ns": {
            "dew": 6667500,
            "dew_cc": 9570000,
            "c": 5471500,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2186,
            "dew_cc": 1.7491,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bedcov",
          "variant": "optimized",
          "ns": {
            "dew": 5224500,
            "dew_cc": 5465000,
            "c": 4026666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2975,
            "dew_cc": 1.3572,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "gorilla",
          "variant": "idiomatic",
          "ns": {
            "dew": 1653000,
            "dew_cc": 1544111,
            "c": 981769,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6837,
            "dew_cc": 1.5728,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "gorilla",
          "variant": "optimized",
          "ns": {
            "dew": 1067692,
            "dew_cc": 1089846,
            "c": 826750,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2914,
            "dew_cc": 1.3182,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fannkuch_redux",
          "variant": "idiomatic",
          "ns": {
            "dew": 1437800,
            "dew_cc": 1505000,
            "c": 1550222,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9275,
            "dew_cc": 0.9708,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fannkuch_redux",
          "variant": "optimized",
          "ns": {
            "dew": 1110230,
            "dew_cc": 986785,
            "c": 913062,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2159,
            "dew_cc": 1.0807,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.3742,
          "dew_cc": 1.3025,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.3943,
          "dew_cc": 1.3565,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.3544,
          "dew_cc": 1.2506,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 372.3,
        "dew_cc": 412.9,
        "c": 17.0,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 500.9,
        "dew_cc": 585.8,
        "c": 67.4,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "16_runtime_dispatch",
      "name": "Runtime & Solvers",
      "cases": [
        {
          "name": "richards",
          "variant": "idiomatic",
          "ns": {
            "dew": 1946250,
            "dew_cc": 1480833,
            "c": 1031000,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.8877,
            "dew_cc": 1.4363,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "richards",
          "variant": "optimized",
          "ns": {
            "dew": 1511111,
            "dew_cc": 1285363,
            "c": 914562,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6523,
            "dew_cc": 1.4054,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "havlak",
          "variant": "idiomatic",
          "ns": {
            "dew": 844538,
            "dew_cc": 1249090,
            "c": 893230,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9455,
            "dew_cc": 1.3984,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "havlak",
          "variant": "optimized",
          "ns": {
            "dew": 670809,
            "dew_cc": 600260,
            "c": 379428,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.7679,
            "dew_cc": 1.582,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "conjugate_gradient",
          "variant": "idiomatic",
          "ns": {
            "dew": 2944000,
            "dew_cc": 2859800,
            "c": 2726600,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0797,
            "dew_cc": 1.0489,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "conjugate_gradient",
          "variant": "optimized",
          "ns": {
            "dew": 2646400,
            "dew_cc": 2563600,
            "c": 2076666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2744,
            "dew_cc": 1.2345,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "factor_rho",
          "variant": "idiomatic",
          "ns": {
            "dew": 3868000,
            "dew_cc": 3968000,
            "c": 3616250,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0696,
            "dew_cc": 1.0973,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "factor_rho",
          "variant": "optimized",
          "ns": {
            "dew": 1855714,
            "dew_cc": 1886714,
            "c": 1546555,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1999,
            "dew_cc": 1.2199,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.3198,
          "dew_cc": 1.2915,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.1982,
          "dew_cc": 1.2331,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.4538,
          "dew_cc": 1.3527,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 390.9,
        "dew_cc": 431.2,
        "c": 17.5,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 565.5,
        "dew_cc": 602.8,
        "c": 68.3,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    }
  ]
};

// Generated from Wave C33 RISC-V 64 results (131 cases, 16 suites, VisionFive 2 SiFive U74 CPU 3).
export const BENCHMARKS_RISCV64: BenchmarkDataset = {
  "cpu": "VisionFive 2 \u00b7 SiFive U74 (RISC-V 64)",
  "resultsFile": "RESULTS_RISCV64.md",
  "totalCases": 131,
  "idiomaticCases": 67,
  "optimizedCases": 64,
  "summary": {
    "all": {
      "dew": 0.9117,
      "dew_cc": 1.0668,
      "c": 1.0,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    },
    "idiomatic": {
      "dew": 1.1159,
      "dew_cc": 1.0819,
      "c": 1.0,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    },
    "optimized": {
      "dew": 0.7379,
      "dew_cc": 1.0512,
      "c": 1.0,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    }
  },
  "buildSummary": {
    "medianCompileMs": {
      "dew": 21.4,
      "dew_cc": 27.3,
      "c": 25.2,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    },
    "medianBinKiB": {
      "dew": 268.2,
      "dew_cc": 127.6,
      "c": 1685.2,
      "rust": null,
      "zig": null,
      "goose": null,
      "faun": null
    },
    "selfHost": [
      {
        "target": "x86_64 rel",
        "time": "1701.8 ms",
        "rss": "27.3 MiB"
      },
      {
        "target": "x86_64 dbg",
        "time": "500.0 ms",
        "rss": "19.3 MiB"
      },
      {
        "target": "aarch64",
        "time": "985.4 ms",
        "rss": "22.0 MiB"
      },
      {
        "target": "riscv64",
        "time": "1032.5 ms",
        "rss": "21.4 MiB"
      },
      {
        "target": "wasm32",
        "time": "999.7 ms",
        "rss": "18.4 MiB"
      }
    ]
  },
  "suites": [
    {
      "id": "01_float_sci",
      "name": "Float & Sci",
      "cases": [
        {
          "name": "nbody",
          "variant": "idiomatic",
          "ns": {
            "dew": 83556344,
            "dew_cc": 83309087,
            "c": 69727457,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1983,
            "dew_cc": 1.1948,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nbody",
          "variant": "optimized",
          "ns": {
            "dew": 39511358,
            "dew_cc": 83308587,
            "c": 69758957,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5664,
            "dew_cc": 1.1942,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "mandelbrot",
          "variant": "idiomatic",
          "ns": {
            "dew": 98468512,
            "dew_cc": 98488762,
            "c": 98674519,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9979,
            "dew_cc": 0.9981,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "mandelbrot",
          "variant": "optimized",
          "ns": {
            "dew": 7623964,
            "dew_cc": 10693800,
            "c": 9768274,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7805,
            "dew_cc": 1.0947,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "matmul",
          "variant": "idiomatic",
          "ns": {
            "dew": 30456105,
            "dew_cc": 37611305,
            "c": 31856644,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.956,
            "dew_cc": 1.1806,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "matmul",
          "variant": "optimized",
          "ns": {
            "dew": 5512404,
            "dew_cc": 37606054,
            "c": 30866866,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.1786,
            "dew_cc": 1.2183,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "spectral_norm",
          "variant": "idiomatic",
          "ns": {
            "dew": 267071991,
            "dew_cc": 299078635,
            "c": 273481423,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9766,
            "dew_cc": 1.0936,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "spectral_norm",
          "variant": "optimized",
          "ns": {
            "dew": 56039322,
            "dew_cc": 299086384,
            "c": 273454422,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.2049,
            "dew_cc": 1.0937,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "idiomatic",
          "ns": {
            "dew": 11979336,
            "dew_cc": 12821610,
            "c": 12096839,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9903,
            "dew_cc": 1.0599,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "optimized",
          "ns": {
            "dew": 9906028,
            "dew_cc": 12819109,
            "c": 12096590,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8189,
            "dew_cc": 1.0597,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6555,
          "dew_cc": 1.1166,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.0203,
          "dew_cc": 1.1029,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.4211,
          "dew_cc": 1.1304,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 54.1,
        "dew_cc": 39.8,
        "c": 25.9,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 258.2,
        "dew_cc": 127.5,
        "c": 1672.4,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "02_int_crypto",
      "name": "Int & Crypto",
      "cases": [
        {
          "name": "sieve",
          "variant": "idiomatic",
          "ns": {
            "dew": 17946003,
            "dew_cc": 21888363,
            "c": 21282597,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8432,
            "dew_cc": 1.0285,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sieve",
          "variant": "optimized",
          "ns": {
            "dew": 2292397,
            "dew_cc": 8253732,
            "c": 5364400,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4273,
            "dew_cc": 1.5386,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sha256",
          "variant": "idiomatic",
          "ns": {
            "dew": 6191423,
            "dew_cc": 6851067,
            "c": 8209980,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7541,
            "dew_cc": 0.8345,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sha256",
          "variant": "optimized",
          "ns": {
            "dew": 6272176,
            "dew_cc": 7926972,
            "c": 7619213,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8232,
            "dew_cc": 1.0404,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "chacha20",
          "variant": "idiomatic",
          "ns": {
            "dew": 8290733,
            "dew_cc": 9916028,
            "c": 11314568,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7327,
            "dew_cc": 0.8764,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "chacha20",
          "variant": "optimized",
          "ns": {
            "dew": 7126699,
            "dew_cc": 9916028,
            "c": 11315317,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6298,
            "dew_cc": 0.8763,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fft",
          "variant": "idiomatic",
          "ns": {
            "dew": 2966645,
            "dew_cc": 3848524,
            "c": 2539821,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1681,
            "dew_cc": 1.5153,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fft",
          "variant": "optimized",
          "ns": {
            "dew": 2500620,
            "dew_cc": 3564100,
            "c": 3343906,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7478,
            "dew_cc": 1.0658,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7402,
          "dew_cc": 1.0689,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 0.8589,
          "dew_cc": 1.0333,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.638,
          "dew_cc": 1.1058,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 17.4,
        "dew_cc": 33.3,
        "c": 25.6,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 222.2,
        "dew_cc": 131.9,
        "c": 1721.5,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "03_parsing_codecs",
      "name": "Parsing & Codecs",
      "cases": [
        {
          "name": "json_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 1083395,
            "dew_cc": 1017403,
            "c": 977723,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1081,
            "dew_cc": 1.0406,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "json_parse",
          "variant": "optimized",
          "ns": {
            "dew": 717454,
            "dew_cc": 1017457,
            "c": 990827,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7241,
            "dew_cc": 1.0269,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "csv_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 4725549,
            "dew_cc": 4730966,
            "c": 5935541,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7961,
            "dew_cc": 0.7971,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "csv_parse",
          "variant": "optimized",
          "ns": {
            "dew": 4719465,
            "dew_cc": 4730799,
            "c": 5935666,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7951,
            "dew_cc": 0.797,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "base64",
          "variant": "idiomatic",
          "ns": {
            "dew": 2766427,
            "dew_cc": 3188902,
            "c": 2343665,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1804,
            "dew_cc": 1.3606,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "base64",
          "variant": "optimized",
          "ns": {
            "dew": 1577683,
            "dew_cc": 1903839,
            "c": 2282980,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6911,
            "dew_cc": 0.8339,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "lz_compress",
          "variant": "idiomatic",
          "ns": {
            "dew": 2312814,
            "dew_cc": 2525220,
            "c": 1746620,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3242,
            "dew_cc": 1.4458,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "lz_compress",
          "variant": "optimized",
          "ns": {
            "dew": 2142726,
            "dew_cc": 2115434,
            "c": 1887838,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.135,
            "dew_cc": 1.1206,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "expr_eval",
          "variant": "idiomatic",
          "ns": {
            "dew": 4402040,
            "dew_cc": 5469403,
            "c": 3823607,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1513,
            "dew_cc": 1.4304,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "expr_eval",
          "variant": "optimized",
          "ns": {
            "dew": 3004459,
            "dew_cc": 3300717,
            "c": 2626523,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1439,
            "dew_cc": 1.2567,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9804,
          "dew_cc": 1.0841,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.0968,
          "dew_cc": 1.1847,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.8763,
          "dew_cc": 0.9921,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 22.7,
        "dew_cc": 28.0,
        "c": 25.0,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 254.2,
        "dew_cc": 127.8,
        "c": 1692.2,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "04_sorting_search",
      "name": "Sorting & Search",
      "cases": [
        {
          "name": "sort_u64",
          "variant": "idiomatic",
          "ns": {
            "dew": 12114840,
            "dew_cc": 13551129,
            "c": 11981086,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0112,
            "dew_cc": 1.131,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sort_u64",
          "variant": "optimized",
          "ns": {
            "dew": 10085533,
            "dew_cc": 8516239,
            "c": 8049226,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.253,
            "dew_cc": 1.058,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sort_u32",
          "variant": "idiomatic",
          "ns": {
            "dew": 10024531,
            "dew_cc": 12799858,
            "c": 10133534,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9892,
            "dew_cc": 1.2631,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sort_u32",
          "variant": "optimized",
          "ns": {
            "dew": 6923944,
            "dew_cc": 8693494,
            "c": 8710244,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7949,
            "dew_cc": 0.9981,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "binary_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 25227457,
            "dew_cc": 26343738,
            "c": 24792195,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0176,
            "dew_cc": 1.0626,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "binary_search",
          "variant": "optimized",
          "ns": {
            "dew": 8385485,
            "dew_cc": 24890948,
            "c": 22904892,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.3661,
            "dew_cc": 1.0867,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "string_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 34382963,
            "dew_cc": 25801222,
            "c": 31426631,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0941,
            "dew_cc": 0.821,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "string_search",
          "variant": "optimized",
          "ns": {
            "dew": 6791440,
            "dew_cc": 25806973,
            "c": 31088871,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.2185,
            "dew_cc": 0.8301,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7388,
          "dew_cc": 1.0217,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.0273,
          "dew_cc": 1.0566,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.5313,
          "dew_cc": 0.9879,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 118.8,
        "dew_cc": 22.1,
        "c": 26.2,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 486.0,
        "dew_cc": 123.8,
        "c": 1669.4,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "05_graphs",
      "name": "Graphs",
      "cases": [
        {
          "name": "dijkstra",
          "variant": "idiomatic",
          "ns": {
            "dew": 6812441,
            "dew_cc": 4585378,
            "c": 4473375,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.5229,
            "dew_cc": 1.025,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "dijkstra",
          "variant": "optimized",
          "ns": {
            "dew": 2398117,
            "dew_cc": 4016862,
            "c": 3641435,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6586,
            "dew_cc": 1.1031,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "idiomatic",
          "ns": {
            "dew": 9640271,
            "dew_cc": 9948279,
            "c": 8293233,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1624,
            "dew_cc": 1.1996,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "optimized",
          "ns": {
            "dew": 4285120,
            "dew_cc": 5072267,
            "c": 4827260,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8877,
            "dew_cc": 1.0508,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "idiomatic",
          "ns": {
            "dew": 4652630,
            "dew_cc": 3681603,
            "c": 4278120,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0875,
            "dew_cc": 0.8606,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "optimized",
          "ns": {
            "dew": 2066432,
            "dew_cc": 2272363,
            "c": 2150518,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9609,
            "dew_cc": 1.0567,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0131,
          "dew_cc": 1.0442,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.244,
          "dew_cc": 1.019,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.8251,
          "dew_cc": 1.0699,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 31.2,
        "dew_cc": 24.9,
        "c": 23.7,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 290.2,
        "dew_cc": 123.7,
        "c": 1673.5,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "06_stdlib_collections",
      "name": "Stdlib",
      "cases": [
        {
          "name": "hashmap_u64",
          "variant": "idiomatic",
          "ns": {
            "dew": 28703053,
            "dew_cc": 34895477,
            "c": 39124346,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7336,
            "dew_cc": 0.8919,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hashmap_u64",
          "variant": "optimized",
          "ns": {
            "dew": 14775663,
            "dew_cc": 23872419,
            "c": 23093397,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6398,
            "dew_cc": 1.0337,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hashmap_str",
          "variant": "idiomatic",
          "ns": {
            "dew": 7643214,
            "dew_cc": 7714716,
            "c": 6818440,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.121,
            "dew_cc": 1.1314,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hashmap_str",
          "variant": "optimized",
          "ns": {
            "dew": 1497514,
            "dew_cc": 1782581,
            "c": 2334982,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6413,
            "dew_cc": 0.7634,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "btree_ordered",
          "variant": "stdlib",
          "ns": {
            "dew": 36408019,
            "dew_cc": 30510105,
            "c": 21440850,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6981,
            "dew_cc": 1.423,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bitset_ops",
          "variant": "idiomatic",
          "ns": {
            "dew": 16968475,
            "dew_cc": 28138788,
            "c": 21580854,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7863,
            "dew_cc": 1.3039,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bitset_ops",
          "variant": "optimized",
          "ns": {
            "dew": 95637,
            "dew_cc": 2825329,
            "c": 2251813,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.0425,
            "dew_cc": 1.2547,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "lru_cache",
          "variant": "stdlib",
          "ns": {
            "dew": 19913807,
            "dew_cc": 9457265,
            "c": 7520960,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.6478,
            "dew_cc": 1.2575,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fenwick_tree",
          "variant": "stdlib",
          "ns": {
            "dew": 44141236,
            "dew_cc": 27143261,
            "c": 27387767,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6117,
            "dew_cc": 0.9911,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7571,
          "dew_cc": 1.0975,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.2936,
          "dew_cc": 1.1517,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.2593,
          "dew_cc": 0.9967,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 22.3,
        "dew_cc": 31.4,
        "c": 24.5,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 286.2,
        "dew_cc": 135.8,
        "c": 1696.2,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "07_numerical_linalg",
      "name": "Linear Algebra",
      "cases": [
        {
          "name": "lu_solve",
          "variant": "idiomatic",
          "ns": {
            "dew": 8327483,
            "dew_cc": 11685827,
            "c": 8495988,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9802,
            "dew_cc": 1.3755,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "lu_solve",
          "variant": "optimized",
          "ns": {
            "dew": 5851539,
            "dew_cc": 9063754,
            "c": 7871470,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7434,
            "dew_cc": 1.1515,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "idiomatic",
          "ns": {
            "dew": 9200507,
            "dew_cc": 11102311,
            "c": 10305788,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8928,
            "dew_cc": 1.0773,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "optimized",
          "ns": {
            "dew": 10362290,
            "dew_cc": 9374262,
            "c": 8183229,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2663,
            "dew_cc": 1.1455,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "prefix_hist",
          "variant": "idiomatic",
          "ns": {
            "dew": 4237369,
            "dew_cc": 4327746,
            "c": 11646827,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.3638,
            "dew_cc": 0.3716,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "prefix_hist",
          "variant": "optimized",
          "ns": {
            "dew": 2724576,
            "dew_cc": 2423318,
            "c": 2180061,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2498,
            "dew_cc": 1.1116,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "idiomatic",
          "ns": {
            "dew": 24689941,
            "dew_cc": 49207128,
            "c": 52045958,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4744,
            "dew_cc": 0.9455,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "optimized",
          "ns": {
            "dew": 17349486,
            "dew_cc": 49209628,
            "c": 52045207,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.3334,
            "dew_cc": 0.9455,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7024,
          "dew_cc": 0.9601,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 0.6234,
          "dew_cc": 0.8494,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.7914,
          "dew_cc": 1.0851,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 12.3,
        "dew_cc": 25.0,
        "c": 23.7,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 218.2,
        "dew_cc": 123.7,
        "c": 1665.3,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "08_codecs_hashing",
      "name": "Hashing & UTF-8",
      "cases": [
        {
          "name": "crc32",
          "variant": "idiomatic",
          "ns": {
            "dew": 6835066,
            "dew_cc": 6477681,
            "c": 6478556,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.055,
            "dew_cc": 0.9999,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "crc32",
          "variant": "optimized",
          "ns": {
            "dew": 3257466,
            "dew_cc": 3464284,
            "c": 2976395,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0944,
            "dew_cc": 1.1639,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "xxhash64",
          "variant": "idiomatic",
          "ns": {
            "dew": 2977770,
            "dew_cc": 2473986,
            "c": 2079915,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.4317,
            "dew_cc": 1.1895,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "xxhash64",
          "variant": "optimized",
          "ns": {
            "dew": 1160941,
            "dew_cc": 1532959,
            "c": 2188561,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5305,
            "dew_cc": 0.7004,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "varint_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 5895040,
            "dew_cc": 5452027,
            "c": 4540377,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2984,
            "dew_cc": 1.2008,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "varint_codec",
          "variant": "optimized",
          "ns": {
            "dew": 8946251,
            "dew_cc": 9200757,
            "c": 7848220,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1399,
            "dew_cc": 1.1723,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "utf8_count",
          "variant": "idiomatic",
          "ns": {
            "dew": 1869373,
            "dew_cc": 1303286,
            "c": 1667703,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1209,
            "dew_cc": 0.7815,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "utf8_count",
          "variant": "optimized",
          "ns": {
            "dew": 1213700,
            "dew_cc": 1303331,
            "c": 1654963,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7334,
            "dew_cc": 0.7875,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0081,
          "dew_cc": 0.9784,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.2176,
          "dew_cc": 1.0279,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.8347,
          "dew_cc": 0.9314,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 14.1,
        "dew_cc": 23.2,
        "c": 25.4,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 214.2,
        "dew_cc": 123.6,
        "c": 1672.4,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "09_dp_search",
      "name": "DP & Search",
      "cases": [
        {
          "name": "knapsack_dp",
          "variant": "idiomatic",
          "ns": {
            "dew": 3180339,
            "dew_cc": 3157713,
            "c": 3700187,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8595,
            "dew_cc": 0.8534,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "knapsack_dp",
          "variant": "optimized",
          "ns": {
            "dew": 1881016,
            "dew_cc": 2433526,
            "c": 2948432,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.638,
            "dew_cc": 0.8254,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "edit_distance",
          "variant": "idiomatic",
          "ns": {
            "dew": 3062210,
            "dew_cc": 2866880,
            "c": 4017279,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7623,
            "dew_cc": 0.7136,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "edit_distance",
          "variant": "optimized",
          "ns": {
            "dew": 75151,
            "dew_cc": 94494,
            "c": 101132,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7431,
            "dew_cc": 0.9344,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "idiomatic",
          "ns": {
            "dew": 118926829,
            "dew_cc": 187442747,
            "c": 102836128,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1565,
            "dew_cc": 1.8227,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "optimized",
          "ns": {
            "dew": 9208007,
            "dew_cc": 12235092,
            "c": 9980529,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9226,
            "dew_cc": 1.2259,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "astar_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 11563074,
            "dew_cc": 9867526,
            "c": 7603712,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.5207,
            "dew_cc": 1.2977,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "astar_grid",
          "variant": "optimized",
          "ns": {
            "dew": 2667974,
            "dew_cc": 7242452,
            "c": 5590531,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.4772,
            "dew_cc": 1.2955,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8368,
          "dew_cc": 1.0736,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.0361,
          "dew_cc": 1.0955,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.6759,
          "dew_cc": 1.052,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 13.7,
        "dew_cc": 23.9,
        "c": 24.7,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 218.2,
        "dew_cc": 123.8,
        "c": 1680.4,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "10_text_encoding",
      "name": "Text & Routing",
      "cases": [
        {
          "name": "huffman_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 12056338,
            "dew_cc": 9888027,
            "c": 10158034,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1869,
            "dew_cc": 0.9734,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "huffman_codec",
          "variant": "optimized",
          "ns": {
            "dew": 1761955,
            "dew_cc": 2726526,
            "c": 2311856,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.7621,
            "dew_cc": 1.1794,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hex_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 20934335,
            "dew_cc": 19080534,
            "c": 22862389,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9157,
            "dew_cc": 0.8346,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "hex_codec",
          "variant": "optimized",
          "ns": {
            "dew": 3522348,
            "dew_cc": 7558211,
            "c": 9591518,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.3672,
            "dew_cc": 0.788,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "glob_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 960212853,
            "dew_cc": 901522453,
            "c": 594462134,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6153,
            "dew_cc": 1.5165,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "glob_match",
          "variant": "optimized",
          "ns": {
            "dew": 2682425,
            "dew_cc": 12967113,
            "c": 14498156,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.185,
            "dew_cc": 0.8944,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 27387016,
            "dew_cc": 25504213,
            "c": 22481379,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2182,
            "dew_cc": 1.1345,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "optimized",
          "ns": {
            "dew": 3206756,
            "dew_cc": 3232840,
            "c": 3680978,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8712,
            "dew_cc": 0.8783,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7465,
          "dew_cc": 1.0025,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.2093,
          "dew_cc": 1.0873,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.4608,
          "dew_cc": 0.9244,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 17.5,
        "dew_cc": 26.1,
        "c": 25.7,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 262.2,
        "dew_cc": 124.1,
        "c": 1675.5,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "11_geometry_spatial",
      "name": "Geometry",
      "cases": [
        {
          "name": "convex_hull",
          "variant": "idiomatic",
          "ns": {
            "dew": 12687605,
            "dew_cc": 12989613,
            "c": 11095060,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1435,
            "dew_cc": 1.1708,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "convex_hull",
          "variant": "optimized",
          "ns": {
            "dew": 1507069,
            "dew_cc": 1974198,
            "c": 2271313,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6635,
            "dew_cc": 0.8692,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "idiomatic",
          "ns": {
            "dew": 10142784,
            "dew_cc": 12572352,
            "c": 11215313,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9044,
            "dew_cc": 1.121,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "optimized",
          "ns": {
            "dew": 227164,
            "dew_cc": 473301,
            "c": 442317,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5136,
            "dew_cc": 1.07,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "idiomatic",
          "ns": {
            "dew": 585434613,
            "dew_cc": 322897523,
            "c": 280985601,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.0835,
            "dew_cc": 1.1492,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "optimized",
          "ns": {
            "dew": 4093114,
            "dew_cc": 7481959,
            "c": 7437458,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5503,
            "dew_cc": 1.006,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "triangle_raster",
          "variant": "idiomatic",
          "ns": {
            "dew": 12609103,
            "dew_cc": 12146089,
            "c": 11232564,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1225,
            "dew_cc": 1.0813,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "triangle_raster",
          "variant": "optimized",
          "ns": {
            "dew": 7572961,
            "dew_cc": 11940584,
            "c": 11295066,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6705,
            "dew_cc": 1.0572,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8617,
          "dew_cc": 1.0616,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.2471,
          "dew_cc": 1.1301,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.5955,
          "dew_cc": 0.9973,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 35.1,
        "dew_cc": 24.3,
        "c": 25.1,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 330.2,
        "dew_cc": 123.6,
        "c": 1677.3,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "12_math_sim",
      "name": "Math & Sim",
      "cases": [
        {
          "name": "bigint_mul",
          "variant": "idiomatic",
          "ns": {
            "dew": 17006475,
            "dew_cc": 18346763,
            "c": 11342567,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.4993,
            "dew_cc": 1.6175,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bigint_mul",
          "variant": "optimized",
          "ns": {
            "dew": 4684297,
            "dew_cc": 7326454,
            "c": 5676408,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8252,
            "dew_cc": 1.2907,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "game_of_life",
          "variant": "idiomatic",
          "ns": {
            "dew": 103665895,
            "dew_cc": 142290475,
            "c": 120221858,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8623,
            "dew_cc": 1.1836,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "game_of_life",
          "variant": "optimized",
          "ns": {
            "dew": 2364357,
            "dew_cc": 2397025,
            "c": 2525720,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9361,
            "dew_cc": 0.949,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "idiomatic",
          "ns": {
            "dew": 139589148,
            "dew_cc": 111260608,
            "c": 108736787,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2837,
            "dew_cc": 1.0232,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "optimized",
          "ns": {
            "dew": 7613713,
            "dew_cc": 35137981,
            "c": 34392210,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.2214,
            "dew_cc": 1.0217,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bloom_filter",
          "variant": "idiomatic",
          "ns": {
            "dew": 9923777,
            "dew_cc": 11891332,
            "c": 6994195,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.4189,
            "dew_cc": 1.7002,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bloom_filter",
          "variant": "optimized",
          "ns": {
            "dew": 7967222,
            "dew_cc": 9221008,
            "c": 5823537,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3681,
            "dew_cc": 1.5834,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9282,
          "dew_cc": 1.266,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.2388,
          "dew_cc": 1.3509,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 0.6955,
          "dew_cc": 1.1865,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 15.9,
        "dew_cc": 29.2,
        "c": 24.2,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 234.2,
        "dew_cc": 127.7,
        "c": 1693.9,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "13_automata_sat",
      "name": "Automata & SAT",
      "cases": [
        {
          "name": "aho_corasick",
          "variant": "idiomatic",
          "ns": {
            "dew": 6317426,
            "dew_cc": 5360774,
            "c": 7576462,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.8338,
            "dew_cc": 0.7076,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "aho_corasick",
          "variant": "optimized",
          "ns": {
            "dew": 2899331,
            "dew_cc": 2826766,
            "c": 2419967,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1981,
            "dew_cc": 1.1681,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "suffix_array",
          "variant": "idiomatic",
          "ns": {
            "dew": 17281232,
            "dew_cc": 14221898,
            "c": 15571935,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1098,
            "dew_cc": 0.9133,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "suffix_array",
          "variant": "optimized",
          "ns": {
            "dew": 10703799,
            "dew_cc": 10553545,
            "c": 10528544,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0166,
            "dew_cc": 1.0024,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "regex_nfa",
          "variant": "idiomatic",
          "ns": {
            "dew": 80741005,
            "dew_cc": 44253736,
            "c": 36900780,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.1881,
            "dew_cc": 1.1993,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "regex_nfa",
          "variant": "optimized",
          "ns": {
            "dew": 2740976,
            "dew_cc": 2270813,
            "c": 2416650,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1342,
            "dew_cc": 0.9397,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sat_dpll",
          "variant": "idiomatic",
          "ns": {
            "dew": 31527881,
            "dew_cc": 30044589,
            "c": 32726414,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9634,
            "dew_cc": 0.9181,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "sat_dpll",
          "variant": "optimized",
          "ns": {
            "dew": 6611934,
            "dew_cc": 4232784,
            "c": 3935110,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6802,
            "dew_cc": 1.0756,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.2078,
          "dew_cc": 0.9788,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.1818,
          "dew_cc": 0.9184,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.2343,
          "dew_cc": 1.043,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 18.1,
        "dew_cc": 26.6,
        "c": 25.0,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 274.2,
        "dew_cc": 128.1,
        "c": 1690.1,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "14_image_halide",
      "name": "Image Pipelines",
      "cases": [
        {
          "name": "bilateral_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 20719078,
            "dew_cc": 18778524,
            "c": 15175924,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3653,
            "dew_cc": 1.2374,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bilateral_grid",
          "variant": "optimized",
          "ns": {
            "dew": 13833136,
            "dew_cc": 11856081,
            "c": 7470708,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.8516,
            "dew_cc": 1.587,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "camera_pipe",
          "variant": "idiomatic",
          "ns": {
            "dew": 41376405,
            "dew_cc": 30075590,
            "c": 21105339,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.9605,
            "dew_cc": 1.425,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "camera_pipe",
          "variant": "optimized",
          "ns": {
            "dew": 26296734,
            "dew_cc": 18270760,
            "c": 16226703,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6206,
            "dew_cc": 1.126,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nl_means",
          "variant": "idiomatic",
          "ns": {
            "dew": 118707815,
            "dew_cc": 105439194,
            "c": 93459858,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2701,
            "dew_cc": 1.1282,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "nl_means",
          "variant": "optimized",
          "ns": {
            "dew": 70957481,
            "dew_cc": 69814449,
            "c": 59921673,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1842,
            "dew_cc": 1.1651,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "jacobi_2d",
          "variant": "idiomatic",
          "ns": {
            "dew": 132476449,
            "dew_cc": 120589366,
            "c": 123032434,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0768,
            "dew_cc": 0.9801,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "jacobi_2d",
          "variant": "optimized",
          "ns": {
            "dew": 142050215,
            "dew_cc": 117510780,
            "c": 109719812,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2947,
            "dew_cc": 1.071,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.4233,
          "dew_cc": 1.2017,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.3832,
          "dew_cc": 1.1817,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.4646,
          "dew_cc": 1.222,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 22.5,
        "dew_cc": 33.8,
        "c": 25.3,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 302.2,
        "dew_cc": 139.8,
        "c": 1725.8,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "15_crypto_combinatorics",
      "name": "BLAKE3 & Comb.",
      "cases": [
        {
          "name": "blake3",
          "variant": "idiomatic",
          "ns": {
            "dew": 9293260,
            "dew_cc": 3643685,
            "c": 3854191,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.4112,
            "dew_cc": 0.9454,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "blake3",
          "variant": "optimized",
          "ns": {
            "dew": 6797939,
            "dew_cc": 2843729,
            "c": 3567349,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.9056,
            "dew_cc": 0.7972,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bedcov",
          "variant": "idiomatic",
          "ns": {
            "dew": 58925894,
            "dew_cc": 53802501,
            "c": 30202843,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.951,
            "dew_cc": 1.7814,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "bedcov",
          "variant": "optimized",
          "ns": {
            "dew": 37031283,
            "dew_cc": 34402210,
            "c": 29854583,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.2404,
            "dew_cc": 1.1523,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "gorilla",
          "variant": "idiomatic",
          "ns": {
            "dew": 12914610,
            "dew_cc": 12048586,
            "c": 12988363,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9943,
            "dew_cc": 0.9276,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "gorilla",
          "variant": "optimized",
          "ns": {
            "dew": 6094545,
            "dew_cc": 6245549,
            "c": 4461458,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.366,
            "dew_cc": 1.3999,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fannkuch_redux",
          "variant": "idiomatic",
          "ns": {
            "dew": 6102545,
            "dew_cc": 5122518,
            "c": 10803801,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.5649,
            "dew_cc": 0.4741,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "fannkuch_redux",
          "variant": "optimized",
          "ns": {
            "dew": 4043529,
            "dew_cc": 4186200,
            "c": 4423790,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.914,
            "dew_cc": 0.9463,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.2927,
          "dew_cc": 0.9871,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.275,
          "dew_cc": 0.9277,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.3107,
          "dew_cc": 1.0503,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 20.4,
        "dew_cc": 35.2,
        "c": 25.9,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 290.2,
        "dew_cc": 139.9,
        "c": 1757.6,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    },
    {
      "id": "16_runtime_dispatch",
      "name": "Runtime & Solvers",
      "cases": [
        {
          "name": "richards",
          "variant": "idiomatic",
          "ns": {
            "dew": 15062170,
            "dew_cc": 12788857,
            "c": 6277675,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 2.3993,
            "dew_cc": 2.0372,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "richards",
          "variant": "optimized",
          "ns": {
            "dew": 9755772,
            "dew_cc": 9467264,
            "c": 7003070,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.3931,
            "dew_cc": 1.3519,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "havlak",
          "variant": "idiomatic",
          "ns": {
            "dew": 11118310,
            "dew_cc": 15168923,
            "c": 16073198,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.6917,
            "dew_cc": 0.9437,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "havlak",
          "variant": "optimized",
          "ns": {
            "dew": 10113532,
            "dew_cc": 6380053,
            "c": 6312676,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.6021,
            "dew_cc": 1.0107,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "conjugate_gradient",
          "variant": "idiomatic",
          "ns": {
            "dew": 47992089,
            "dew_cc": 51962199,
            "c": 47929337,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.0013,
            "dew_cc": 1.0841,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "conjugate_gradient",
          "variant": "optimized",
          "ns": {
            "dew": 47167816,
            "dew_cc": 42846445,
            "c": 40764387,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1571,
            "dew_cc": 1.0511,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "factor_rho",
          "variant": "idiomatic",
          "ns": {
            "dew": 17212730,
            "dew_cc": 16713466,
            "c": 15553934,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 1.1066,
            "dew_cc": 1.0745,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        },
        {
          "name": "factor_rho",
          "variant": "optimized",
          "ns": {
            "dew": 7562711,
            "dew_cc": 7616713,
            "c": 8049724,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          },
          "ratios": {
            "dew": 0.9395,
            "dew_cc": 0.9462,
            "c": 1.0,
            "rust": null,
            "zig": null,
            "goose": null,
            "faun": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.2056,
          "dew_cc": 1.1493,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "idiomatic": {
          "dew": 1.1645,
          "dew_cc": 1.2233,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        },
        "optimized": {
          "dew": 1.2481,
          "dew_cc": 1.0797,
          "c": 1.0,
          "rust": null,
          "zig": null,
          "goose": null,
          "faun": null
        }
      },
      "buildMs": {
        "dew": 22.5,
        "dew_cc": 34.9,
        "c": 25.4,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      },
      "binKiB": {
        "dew": 350.2,
        "dew_cc": 144.3,
        "c": 1737.6,
        "rust": null,
        "zig": null,
        "goose": null,
        "faun": null
      }
    }
  ]
};

export const BENCHMARK_DATASETS: Record<BenchArch, BenchmarkDataset> = {
  x86_64: BENCHMARKS,
  aarch64: BENCHMARKS_AARCH64,
  riscv64: BENCHMARKS_RISCV64,
};
