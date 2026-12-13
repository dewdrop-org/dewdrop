// Generated from build/benchmarks/results.json (99 cases, 12 suites, CPU 4).

export type BenchLang = 'dew' | 'c' | 'rust' | 'zig' | 'goose';
export type BenchScope = 'all' | 'idiomatic' | 'optimized';
export type BenchArch = 'x86_64' | 'aarch64' | 'riscv64';

export interface BenchCase {
  name: string;
  variant: 'idiomatic' | 'optimized' | 'stdlib';
  ns: Record<BenchLang, number>;
  ratios: Record<BenchLang, number>;
}

export interface BenchSuite {
  id: string;
  name: string;
  cases: BenchCase[];
  geomean: Record<BenchScope, Record<BenchLang, number> | null>;
  buildMs: Record<BenchLang, number>;
  binKiB: Record<BenchLang, number>;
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
  summary: Record<BenchScope, Record<BenchLang, number>>;
  buildSummary: {
    medianCompileMs: Record<BenchLang, number>;
    medianBinKiB: Record<BenchLang, number>;
    peakRssMiB?: Record<BenchLang, number>;
    selfHost: SelfHostStat[];
  };
  suites: BenchSuite[];
}

export const BENCHMARKS: BenchmarkDataset = {
  "cpu": "Ryzen 7 8845HS",
  "resultsFile": "RESULTS.md",
  "totalCases": 99,
  "idiomaticCases": 51,
  "optimizedCases": 48,
  "summary": {
    "all": {
      "dew": 0.8146,
      "c": 1.0,
      "rust": 1.0319,
      "zig": 1.0933,
      "goose": 1.28
    },
    "idiomatic": {
      "dew": 0.6931,
      "c": 1.0,
      "rust": 1.0466,
      "zig": 1.1869,
      "goose": 1.0761
    },
    "optimized": {
      "dew": 0.9671,
      "c": 1.0,
      "rust": 1.0166,
      "zig": 1.002,
      "goose": 1.5392
    }
  },
  "buildSummary": {
    "medianCompileMs": {
      "dew": 11.4,
      "c": 354.5,
      "rust": 1818.2,
      "zig": 696.2,
      "goose": 482.2
    },
    "medianBinKiB": {
      "dew": 194.8,
      "c": 33.7,
      "rust": 1981.9,
      "zig": 1204.7,
      "goose": 99.3
    },
    "peakRssMiB": {
      "dew": 5.1,
      "goose": 77.2,
      "c": 139.9,
      "zig": 158.4,
      "rust": 221.2
    },
    "selfHost": [
      {
        "target": "x86_64 rel",
        "time": "440.9 ms",
        "rss": "26.1 MiB"
      },
      {
        "target": "x86_64 dbg",
        "time": "182.1 ms",
        "rss": "16.9 MiB"
      },
      {
        "target": "aarch64",
        "time": "221.8 ms",
        "rss": "22.3 MiB"
      },
      {
        "target": "riscv64",
        "time": "366.0 ms",
        "rss": "24.7 MiB"
      },
      {
        "target": "wasm32",
        "time": "225.7 ms",
        "rss": "19.9 MiB"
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
            "dew": 2106294,
            "c": 1528681,
            "rust": 1881741,
            "zig": 1374417,
            "goose": 2345440
          },
          "ratios": {
            "dew": 1.3779,
            "c": 1.0,
            "rust": 1.231,
            "zig": 0.8991,
            "goose": 1.5343
          }
        },
        {
          "name": "nbody",
          "variant": "optimized",
          "ns": {
            "dew": 1209819,
            "c": 994870,
            "rust": 1005374,
            "zig": 1026760,
            "goose": 2182150
          },
          "ratios": {
            "dew": 1.2161,
            "c": 1.0,
            "rust": 1.0106,
            "zig": 1.0321,
            "goose": 2.1934
          }
        },
        {
          "name": "mandelbrot",
          "variant": "idiomatic",
          "ns": {
            "dew": 2328600,
            "c": 7724212,
            "rust": 9085618,
            "zig": 9070260,
            "goose": 8616819
          },
          "ratios": {
            "dew": 0.3015,
            "c": 1.0,
            "rust": 1.1763,
            "zig": 1.1743,
            "goose": 1.1156
          }
        },
        {
          "name": "mandelbrot",
          "variant": "optimized",
          "ns": {
            "dew": 313136,
            "c": 290733,
            "rust": 315633,
            "zig": 344107,
            "goose": 955503
          },
          "ratios": {
            "dew": 1.0771,
            "c": 1.0,
            "rust": 1.0856,
            "zig": 1.1836,
            "goose": 3.2865
          }
        },
        {
          "name": "matmul",
          "variant": "idiomatic",
          "ns": {
            "dew": 191161,
            "c": 1458723,
            "rust": 1440712,
            "zig": 1451406,
            "goose": 1657816
          },
          "ratios": {
            "dew": 0.131,
            "c": 1.0,
            "rust": 0.9877,
            "zig": 0.995,
            "goose": 1.1365
          }
        },
        {
          "name": "matmul",
          "variant": "optimized",
          "ns": {
            "dew": 67814,
            "c": 66261,
            "rust": 71819,
            "zig": 69094,
            "goose": 265040
          },
          "ratios": {
            "dew": 1.0234,
            "c": 1.0,
            "rust": 1.0839,
            "zig": 1.0428,
            "goose": 3.9999
          }
        },
        {
          "name": "spectral_norm",
          "variant": "idiomatic",
          "ns": {
            "dew": 1858283,
            "c": 5982547,
            "rust": 6078026,
            "zig": 6211031,
            "goose": 6434531
          },
          "ratios": {
            "dew": 0.3106,
            "c": 1.0,
            "rust": 1.016,
            "zig": 1.0382,
            "goose": 1.0756
          }
        },
        {
          "name": "spectral_norm",
          "variant": "optimized",
          "ns": {
            "dew": 1475395,
            "c": 1462065,
            "rust": 1466623,
            "zig": 1462348,
            "goose": 3146329
          },
          "ratios": {
            "dew": 1.0091,
            "c": 1.0,
            "rust": 1.0031,
            "zig": 1.0002,
            "goose": 2.152
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "idiomatic",
          "ns": {
            "dew": 531126,
            "c": 459037,
            "rust": 500529,
            "zig": 508275,
            "goose": 607138
          },
          "ratios": {
            "dew": 1.157,
            "c": 1.0,
            "rust": 1.0904,
            "zig": 1.1073,
            "goose": 1.3226
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "optimized",
          "ns": {
            "dew": 133410,
            "c": 136725,
            "rust": 125449,
            "zig": 123333,
            "goose": 330126
          },
          "ratios": {
            "dew": 0.9758,
            "c": 1.0,
            "rust": 0.9175,
            "zig": 0.9021,
            "goose": 2.4145
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6937,
          "c": 1.0,
          "rust": 1.0566,
          "zig": 1.0333,
          "goose": 1.8271
        },
        "idiomatic": {
          "dew": 0.4553,
          "c": 1.0,
          "rust": 1.0964,
          "zig": 1.0385,
          "goose": 1.2258
        },
        "optimized": {
          "dew": 1.0571,
          "c": 1.0,
          "rust": 1.0182,
          "zig": 1.0282,
          "goose": 2.7234
        }
      },
      "buildMs": {
        "dew": 159.9,
        "c": 360.9,
        "rust": 1908.2,
        "zig": 693.8,
        "goose": 489.3
      },
      "binKiB": {
        "dew": 194.2,
        "c": 41.2,
        "rust": 1998.6,
        "zig": 1219.1,
        "goose": 111.6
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
            "dew": 525465,
            "c": 667864,
            "rust": 722082,
            "zig": 1536418,
            "goose": 1025997
          },
          "ratios": {
            "dew": 0.7868,
            "c": 1.0,
            "rust": 1.0812,
            "zig": 2.3005,
            "goose": 1.5362
          }
        },
        {
          "name": "sieve",
          "variant": "optimized",
          "ns": {
            "dew": 150852,
            "c": 236374,
            "rust": 130733,
            "zig": 132876,
            "goose": 257556
          },
          "ratios": {
            "dew": 0.6382,
            "c": 1.0,
            "rust": 0.5531,
            "zig": 0.5621,
            "goose": 1.0896
          }
        },
        {
          "name": "sha256",
          "variant": "idiomatic",
          "ns": {
            "dew": 807511,
            "c": 1058344,
            "rust": 695347,
            "zig": 675338,
            "goose": 645968
          },
          "ratios": {
            "dew": 0.763,
            "c": 1.0,
            "rust": 0.657,
            "zig": 0.6381,
            "goose": 0.6104
          }
        },
        {
          "name": "sha256",
          "variant": "optimized",
          "ns": {
            "dew": 689692,
            "c": 621505,
            "rust": 618710,
            "zig": 575277,
            "goose": 625640
          },
          "ratios": {
            "dew": 1.1097,
            "c": 1.0,
            "rust": 0.9955,
            "zig": 0.9256,
            "goose": 1.0067
          }
        },
        {
          "name": "chacha20",
          "variant": "idiomatic",
          "ns": {
            "dew": 1503318,
            "c": 1223834,
            "rust": 1180913,
            "zig": 1146950,
            "goose": 1483756
          },
          "ratios": {
            "dew": 1.2284,
            "c": 1.0,
            "rust": 0.9649,
            "zig": 0.9372,
            "goose": 1.2124
          }
        },
        {
          "name": "chacha20",
          "variant": "optimized",
          "ns": {
            "dew": 279424,
            "c": 245680,
            "rust": 245184,
            "zig": 242463,
            "goose": 523254
          },
          "ratios": {
            "dew": 1.1373,
            "c": 1.0,
            "rust": 0.998,
            "zig": 0.9869,
            "goose": 2.1298
          }
        },
        {
          "name": "fft",
          "variant": "idiomatic",
          "ns": {
            "dew": 123578,
            "c": 126771,
            "rust": 130867,
            "zig": 131952,
            "goose": 121525
          },
          "ratios": {
            "dew": 0.9748,
            "c": 1.0,
            "rust": 1.0323,
            "zig": 1.0409,
            "goose": 0.9586
          }
        },
        {
          "name": "fft",
          "variant": "optimized",
          "ns": {
            "dew": 54451,
            "c": 55168,
            "rust": 52053,
            "zig": 57831,
            "goose": 88627
          },
          "ratios": {
            "dew": 0.987,
            "c": 1.0,
            "rust": 0.9435,
            "zig": 1.0483,
            "goose": 1.6065
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9324,
          "c": 1.0,
          "rust": 0.8822,
          "zig": 0.968,
          "goose": 1.1925
        },
        "idiomatic": {
          "dew": 0.9208,
          "c": 1.0,
          "rust": 0.9171,
          "zig": 1.0939,
          "goose": 1.0217
        },
        "optimized": {
          "dew": 0.9443,
          "c": 1.0,
          "rust": 0.8486,
          "zig": 0.8565,
          "goose": 1.3919
        }
      },
      "buildMs": {
        "dew": 10.6,
        "c": 427.1,
        "rust": 1817.9,
        "zig": 656.5,
        "goose": 475.1
      },
      "binKiB": {
        "dew": 175.4,
        "c": 33.3,
        "rust": 1971.8,
        "zig": 1191.0,
        "goose": 99.4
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
            "dew": 72739,
            "c": 113590,
            "rust": 83645,
            "zig": 65989,
            "goose": 66911
          },
          "ratios": {
            "dew": 0.6404,
            "c": 1.0,
            "rust": 0.7364,
            "zig": 0.5809,
            "goose": 0.5891
          }
        },
        {
          "name": "json_parse",
          "variant": "optimized",
          "ns": {
            "dew": 57350,
            "c": 52794,
            "rust": 51515,
            "zig": 49522,
            "goose": 58242
          },
          "ratios": {
            "dew": 1.0863,
            "c": 1.0,
            "rust": 0.9758,
            "zig": 0.938,
            "goose": 1.1032
          }
        },
        {
          "name": "csv_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 311717,
            "c": 385458,
            "rust": 472393,
            "zig": 445501,
            "goose": 378541
          },
          "ratios": {
            "dew": 0.8087,
            "c": 1.0,
            "rust": 1.2255,
            "zig": 1.1558,
            "goose": 0.9821
          }
        },
        {
          "name": "csv_parse",
          "variant": "optimized",
          "ns": {
            "dew": 240726,
            "c": 211860,
            "rust": 206144,
            "zig": 256988,
            "goose": 356126
          },
          "ratios": {
            "dew": 1.1363,
            "c": 1.0,
            "rust": 0.973,
            "zig": 1.213,
            "goose": 1.6809
          }
        },
        {
          "name": "base64",
          "variant": "idiomatic",
          "ns": {
            "dew": 139542,
            "c": 212928,
            "rust": 266881,
            "zig": 208955,
            "goose": 241206
          },
          "ratios": {
            "dew": 0.6553,
            "c": 1.0,
            "rust": 1.2534,
            "zig": 0.9813,
            "goose": 1.1328
          }
        },
        {
          "name": "base64",
          "variant": "optimized",
          "ns": {
            "dew": 126254,
            "c": 190709,
            "rust": 191712,
            "zig": 186534,
            "goose": 177988
          },
          "ratios": {
            "dew": 0.662,
            "c": 1.0,
            "rust": 1.0053,
            "zig": 0.9781,
            "goose": 0.9333
          }
        },
        {
          "name": "lz_compress",
          "variant": "idiomatic",
          "ns": {
            "dew": 251774,
            "c": 183175,
            "rust": 245847,
            "zig": 187234,
            "goose": 261369
          },
          "ratios": {
            "dew": 1.3745,
            "c": 1.0,
            "rust": 1.3421,
            "zig": 1.0222,
            "goose": 1.4269
          }
        },
        {
          "name": "lz_compress",
          "variant": "optimized",
          "ns": {
            "dew": 184120,
            "c": 161892,
            "rust": 163058,
            "zig": 159481,
            "goose": 209310
          },
          "ratios": {
            "dew": 1.1373,
            "c": 1.0,
            "rust": 1.0072,
            "zig": 0.9851,
            "goose": 1.2929
          }
        },
        {
          "name": "expr_eval",
          "variant": "idiomatic",
          "ns": {
            "dew": 376739,
            "c": 246961,
            "rust": 232271,
            "zig": 234124,
            "goose": 325075
          },
          "ratios": {
            "dew": 1.5255,
            "c": 1.0,
            "rust": 0.9405,
            "zig": 0.948,
            "goose": 1.3163
          }
        },
        {
          "name": "expr_eval",
          "variant": "optimized",
          "ns": {
            "dew": 251929,
            "c": 194821,
            "rust": 253195,
            "zig": 216177,
            "goose": 263706
          },
          "ratios": {
            "dew": 1.2931,
            "c": 1.0,
            "rust": 1.2996,
            "zig": 1.1096,
            "goose": 1.3536
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9845,
          "c": 1.0,
          "rust": 1.0596,
          "zig": 0.975,
          "goose": 1.1406
        },
        "idiomatic": {
          "dew": 0.9342,
          "c": 1.0,
          "rust": 1.0738,
          "zig": 0.9142,
          "goose": 1.0424
        },
        "optimized": {
          "dew": 1.0374,
          "c": 1.0,
          "rust": 1.0455,
          "zig": 1.04,
          "goose": 1.2481
        }
      },
      "buildMs": {
        "dew": 11.3,
        "c": 371.1,
        "rust": 1874.3,
        "zig": 1237.0,
        "goose": 566.7
      },
      "binKiB": {
        "dew": 195.4,
        "c": 33.7,
        "rust": 1990.5,
        "zig": 1424.9,
        "goose": 99.6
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
            "dew": 893939,
            "c": 3696310,
            "rust": 921755,
            "zig": 3739885,
            "goose": 1318108
          },
          "ratios": {
            "dew": 0.2418,
            "c": 1.0,
            "rust": 0.2494,
            "zig": 1.0118,
            "goose": 0.3566
          }
        },
        {
          "name": "sort_u64",
          "variant": "optimized",
          "ns": {
            "dew": 412329,
            "c": 457916,
            "rust": 492837,
            "zig": 465294,
            "goose": 550510
          },
          "ratios": {
            "dew": 0.9004,
            "c": 1.0,
            "rust": 1.0763,
            "zig": 1.0161,
            "goose": 1.2022
          }
        },
        {
          "name": "sort_u32",
          "variant": "idiomatic",
          "ns": {
            "dew": 871260,
            "c": 3626949,
            "rust": 917119,
            "zig": 3411202,
            "goose": 1297640
          },
          "ratios": {
            "dew": 0.2402,
            "c": 1.0,
            "rust": 0.2529,
            "zig": 0.9405,
            "goose": 0.3578
          }
        },
        {
          "name": "sort_u32",
          "variant": "optimized",
          "ns": {
            "dew": 322879,
            "c": 297067,
            "rust": 299332,
            "zig": 302642,
            "goose": 365285
          },
          "ratios": {
            "dew": 1.0869,
            "c": 1.0,
            "rust": 1.0076,
            "zig": 1.0188,
            "goose": 1.2296
          }
        },
        {
          "name": "binary_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 6300765,
            "c": 5901746,
            "rust": 6223234,
            "zig": 6335360,
            "goose": 6323928
          },
          "ratios": {
            "dew": 1.0676,
            "c": 1.0,
            "rust": 1.0545,
            "zig": 1.0735,
            "goose": 1.0715
          }
        },
        {
          "name": "binary_search",
          "variant": "optimized",
          "ns": {
            "dew": 1823859,
            "c": 1581841,
            "rust": 1735420,
            "zig": 1769514,
            "goose": 1970790
          },
          "ratios": {
            "dew": 1.153,
            "c": 1.0,
            "rust": 1.0971,
            "zig": 1.1186,
            "goose": 1.2459
          }
        },
        {
          "name": "string_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 1125514,
            "c": 2641117,
            "rust": 2991408,
            "zig": 2566351,
            "goose": 3896058
          },
          "ratios": {
            "dew": 0.4262,
            "c": 1.0,
            "rust": 1.1326,
            "zig": 0.9717,
            "goose": 1.4752
          }
        },
        {
          "name": "string_search",
          "variant": "optimized",
          "ns": {
            "dew": 207457,
            "c": 244834,
            "rust": 257983,
            "zig": 245883,
            "goose": 2206868
          },
          "ratios": {
            "dew": 0.8473,
            "c": 1.0,
            "rust": 1.0537,
            "zig": 1.0043,
            "goose": 9.0137
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6314,
          "c": 1.0,
          "rust": 0.7446,
          "zig": 1.0181,
          "goose": 1.1631
        },
        "idiomatic": {
          "dew": 0.4032,
          "c": 1.0,
          "rust": 0.5239,
          "zig": 0.9982,
          "goose": 0.6701
        },
        "optimized": {
          "dew": 0.9888,
          "c": 1.0,
          "rust": 1.0581,
          "zig": 1.0385,
          "goose": 2.0185
        }
      },
      "buildMs": {
        "dew": 76.4,
        "c": 341.7,
        "rust": 1808.6,
        "zig": 836.7,
        "goose": 444.6
      },
      "binKiB": {
        "dew": 391.0,
        "c": 29.6,
        "rust": 1983.3,
        "zig": 1215.0,
        "goose": 91.9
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
            "dew": 696974,
            "c": 475093,
            "rust": 692399,
            "zig": 821351,
            "goose": 816365
          },
          "ratios": {
            "dew": 1.467,
            "c": 1.0,
            "rust": 1.4574,
            "zig": 1.7288,
            "goose": 1.7183
          }
        },
        {
          "name": "dijkstra",
          "variant": "optimized",
          "ns": {
            "dew": 376165,
            "c": 354983,
            "rust": 350409,
            "zig": 351994,
            "goose": 383465
          },
          "ratios": {
            "dew": 1.0597,
            "c": 1.0,
            "rust": 0.9871,
            "zig": 0.9916,
            "goose": 1.0802
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "idiomatic",
          "ns": {
            "dew": 681291,
            "c": 2320306,
            "rust": 665609,
            "zig": 2338939,
            "goose": 916178
          },
          "ratios": {
            "dew": 0.2936,
            "c": 1.0,
            "rust": 0.2869,
            "zig": 1.008,
            "goose": 0.3949
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "optimized",
          "ns": {
            "dew": 214694,
            "c": 194879,
            "rust": 192540,
            "zig": 197886,
            "goose": 212259
          },
          "ratios": {
            "dew": 1.1017,
            "c": 1.0,
            "rust": 0.988,
            "zig": 1.0154,
            "goose": 1.0892
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "idiomatic",
          "ns": {
            "dew": 627643,
            "c": 251613,
            "rust": 342605,
            "zig": 463043,
            "goose": 386779
          },
          "ratios": {
            "dew": 2.4945,
            "c": 1.0,
            "rust": 1.3616,
            "zig": 1.8403,
            "goose": 1.5372
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "optimized",
          "ns": {
            "dew": 207586,
            "c": 105339,
            "rust": 178027,
            "zig": 97532,
            "goose": 234032
          },
          "ratios": {
            "dew": 1.9706,
            "c": 1.0,
            "rust": 1.69,
            "zig": 0.9259,
            "goose": 2.2217
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.1628,
          "c": 1.0,
          "rust": 0.9895,
          "zig": 1.2003,
          "goose": 1.182
        },
        "idiomatic": {
          "dew": 1.0242,
          "c": 1.0,
          "rust": 0.8288,
          "zig": 1.4747,
          "goose": 1.0142
        },
        "optimized": {
          "dew": 1.3201,
          "c": 1.0,
          "rust": 1.1812,
          "zig": 0.9769,
          "goose": 1.3775
        }
      },
      "buildMs": {
        "dew": 39.0,
        "c": 185.8,
        "rust": 1698.8,
        "zig": 697.6,
        "goose": 532.1
      },
      "binKiB": {
        "dew": 227.4,
        "c": 33.3,
        "rust": 1969.3,
        "zig": 1231.2,
        "goose": 95.1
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
            "dew": 2731280,
            "c": 3166542,
            "rust": 1765252,
            "zig": 4342159,
            "goose": 2242512
          },
          "ratios": {
            "dew": 0.8625,
            "c": 1.0,
            "rust": 0.5575,
            "zig": 1.3713,
            "goose": 0.7082
          }
        },
        {
          "name": "hashmap_u64",
          "variant": "optimized",
          "ns": {
            "dew": 1122467,
            "c": 1016338,
            "rust": 1021902,
            "zig": 981679,
            "goose": 1075401
          },
          "ratios": {
            "dew": 1.1044,
            "c": 1.0,
            "rust": 1.0055,
            "zig": 0.9659,
            "goose": 1.0581
          }
        },
        {
          "name": "hashmap_str",
          "variant": "idiomatic",
          "ns": {
            "dew": 725306,
            "c": 359129,
            "rust": 1647956,
            "zig": 317150,
            "goose": 276802
          },
          "ratios": {
            "dew": 2.0196,
            "c": 1.0,
            "rust": 4.5888,
            "zig": 0.8831,
            "goose": 0.7708
          }
        },
        {
          "name": "hashmap_str",
          "variant": "optimized",
          "ns": {
            "dew": 164491,
            "c": 161812,
            "rust": 150167,
            "zig": 143437,
            "goose": 236414
          },
          "ratios": {
            "dew": 1.0166,
            "c": 1.0,
            "rust": 0.928,
            "zig": 0.8864,
            "goose": 1.461
          }
        },
        {
          "name": "btree_ordered",
          "variant": "stdlib",
          "ns": {
            "dew": 3527773,
            "c": 4063613,
            "rust": 3462878,
            "zig": 4211283,
            "goose": 3986645
          },
          "ratios": {
            "dew": 0.8681,
            "c": 1.0,
            "rust": 0.8522,
            "zig": 1.0363,
            "goose": 0.9811
          }
        },
        {
          "name": "bitset_ops",
          "variant": "idiomatic",
          "ns": {
            "dew": 553138,
            "c": 718322,
            "rust": 728671,
            "zig": 2075229,
            "goose": 2841224
          },
          "ratios": {
            "dew": 0.77,
            "c": 1.0,
            "rust": 1.0144,
            "zig": 2.889,
            "goose": 3.9554
          }
        },
        {
          "name": "bitset_ops",
          "variant": "optimized",
          "ns": {
            "dew": 508659,
            "c": 548570,
            "rust": 546489,
            "zig": 549296,
            "goose": 450813
          },
          "ratios": {
            "dew": 0.9272,
            "c": 1.0,
            "rust": 0.9962,
            "zig": 1.0013,
            "goose": 0.8218
          }
        },
        {
          "name": "lru_cache",
          "variant": "stdlib",
          "ns": {
            "dew": 1083394,
            "c": 592992,
            "rust": 658665,
            "zig": 2566107,
            "goose": 878130
          },
          "ratios": {
            "dew": 1.827,
            "c": 1.0,
            "rust": 1.1107,
            "zig": 4.3274,
            "goose": 1.4808
          }
        },
        {
          "name": "fenwick_tree",
          "variant": "stdlib",
          "ns": {
            "dew": 2674745,
            "c": 3550125,
            "rust": 2496662,
            "zig": 3519000,
            "goose": 2725643
          },
          "ratios": {
            "dew": 0.7534,
            "c": 1.0,
            "rust": 0.7033,
            "zig": 0.9912,
            "goose": 0.7678
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0585,
          "c": 1.0,
          "rust": 1.054,
          "zig": 1.3335,
          "goose": 1.1323
        },
        "idiomatic": {
          "dew": 1.0818,
          "c": 1.0,
          "rust": 1.0954,
          "zig": 1.5799,
          "goose": 1.1578
        },
        "optimized": {
          "dew": 1.0135,
          "c": 1.0,
          "rust": 0.9759,
          "zig": 0.95,
          "goose": 1.083
        }
      },
      "buildMs": {
        "dew": 43.8,
        "c": 384.1,
        "rust": 2022.8,
        "zig": 903.5,
        "goose": 583.1
      },
      "binKiB": {
        "dew": 291.6,
        "c": 33.7,
        "rust": 2002.1,
        "zig": 1268.0,
        "goose": 103.6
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
            "dew": 123158,
            "c": 107952,
            "rust": 346892,
            "zig": 229862,
            "goose": 206890
          },
          "ratios": {
            "dew": 1.1409,
            "c": 1.0,
            "rust": 3.2134,
            "zig": 2.1293,
            "goose": 1.9165
          }
        },
        {
          "name": "lu_solve",
          "variant": "optimized",
          "ns": {
            "dew": 80838,
            "c": 85093,
            "rust": 78709,
            "zig": 69593,
            "goose": 184770
          },
          "ratios": {
            "dew": 0.95,
            "c": 1.0,
            "rust": 0.925,
            "zig": 0.8178,
            "goose": 2.1714
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "idiomatic",
          "ns": {
            "dew": 184595,
            "c": 253544,
            "rust": 257548,
            "zig": 826326,
            "goose": 552303
          },
          "ratios": {
            "dew": 0.7281,
            "c": 1.0,
            "rust": 1.0158,
            "zig": 3.2591,
            "goose": 2.1783
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "optimized",
          "ns": {
            "dew": 92999,
            "c": 111468,
            "rust": 104511,
            "zig": 107737,
            "goose": 185164
          },
          "ratios": {
            "dew": 0.8343,
            "c": 1.0,
            "rust": 0.9376,
            "zig": 0.9665,
            "goose": 1.6611
          }
        },
        {
          "name": "prefix_hist",
          "variant": "idiomatic",
          "ns": {
            "dew": 108192,
            "c": 120124,
            "rust": 137904,
            "zig": 683668,
            "goose": 135387
          },
          "ratios": {
            "dew": 0.9007,
            "c": 1.0,
            "rust": 1.148,
            "zig": 5.6914,
            "goose": 1.1271
          }
        },
        {
          "name": "prefix_hist",
          "variant": "optimized",
          "ns": {
            "dew": 90050,
            "c": 93072,
            "rust": 94425,
            "zig": 102231,
            "goose": 88254
          },
          "ratios": {
            "dew": 0.9675,
            "c": 1.0,
            "rust": 1.0145,
            "zig": 1.0984,
            "goose": 0.9482
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "idiomatic",
          "ns": {
            "dew": 1223903,
            "c": 3666634,
            "rust": 3056047,
            "zig": 3068596,
            "goose": 3806032
          },
          "ratios": {
            "dew": 0.3338,
            "c": 1.0,
            "rust": 0.8335,
            "zig": 0.8369,
            "goose": 1.038
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "optimized",
          "ns": {
            "dew": 1017326,
            "c": 1313252,
            "rust": 1297326,
            "zig": 1300504,
            "goose": 2354367
          },
          "ratios": {
            "dew": 0.7747,
            "c": 1.0,
            "rust": 0.9879,
            "zig": 0.9903,
            "goose": 1.7928
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7878,
          "c": 1.0,
          "rust": 1.133,
          "zig": 1.5195,
          "goose": 1.5295
        },
        "idiomatic": {
          "dew": 0.7069,
          "c": 1.0,
          "rust": 1.3294,
          "zig": 2.3978,
          "goose": 1.4866
        },
        "optimized": {
          "dew": 0.8779,
          "c": 1.0,
          "rust": 0.9656,
          "zig": 0.9629,
          "goose": 1.5736
        }
      },
      "buildMs": {
        "dew": 9.2,
        "c": 349.7,
        "rust": 1762.8,
        "zig": 590.0,
        "goose": 363.0
      },
      "binKiB": {
        "dew": 171.4,
        "c": 33.7,
        "rust": 1977.1,
        "zig": 1168.7,
        "goose": 95.5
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
            "dew": 1704112,
            "c": 1695732,
            "rust": 1689778,
            "zig": 1688367,
            "goose": 1695020
          },
          "ratios": {
            "dew": 1.0049,
            "c": 1.0,
            "rust": 0.9965,
            "zig": 0.9957,
            "goose": 0.9996
          }
        },
        {
          "name": "crc32",
          "variant": "optimized",
          "ns": {
            "dew": 327444,
            "c": 309624,
            "rust": 475854,
            "zig": 302572,
            "goose": 284148
          },
          "ratios": {
            "dew": 1.0576,
            "c": 1.0,
            "rust": 1.5369,
            "zig": 0.9772,
            "goose": 0.9177
          }
        },
        {
          "name": "xxhash64",
          "variant": "idiomatic",
          "ns": {
            "dew": 55288,
            "c": 55052,
            "rust": 227270,
            "zig": 54827,
            "goose": 191446
          },
          "ratios": {
            "dew": 1.0043,
            "c": 1.0,
            "rust": 4.1283,
            "zig": 0.9959,
            "goose": 3.4775
          }
        },
        {
          "name": "xxhash64",
          "variant": "optimized",
          "ns": {
            "dew": 54979,
            "c": 54798,
            "rust": 54829,
            "zig": 54963,
            "goose": 181416
          },
          "ratios": {
            "dew": 1.0033,
            "c": 1.0,
            "rust": 1.0006,
            "zig": 1.003,
            "goose": 3.3106
          }
        },
        {
          "name": "varint_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 1233714,
            "c": 1051586,
            "rust": 1202556,
            "zig": 1086505,
            "goose": 1219905
          },
          "ratios": {
            "dew": 1.1732,
            "c": 1.0,
            "rust": 1.1436,
            "zig": 1.0332,
            "goose": 1.1601
          }
        },
        {
          "name": "varint_codec",
          "variant": "optimized",
          "ns": {
            "dew": 788615,
            "c": 823470,
            "rust": 825804,
            "zig": 834141,
            "goose": 713185
          },
          "ratios": {
            "dew": 0.9577,
            "c": 1.0,
            "rust": 1.0028,
            "zig": 1.013,
            "goose": 0.8661
          }
        },
        {
          "name": "utf8_count",
          "variant": "idiomatic",
          "ns": {
            "dew": 119920,
            "c": 155512,
            "rust": 185372,
            "zig": 175037,
            "goose": 126154
          },
          "ratios": {
            "dew": 0.7711,
            "c": 1.0,
            "rust": 1.192,
            "zig": 1.1256,
            "goose": 0.8112
          }
        },
        {
          "name": "utf8_count",
          "variant": "optimized",
          "ns": {
            "dew": 25489,
            "c": 22470,
            "rust": 23404,
            "zig": 22298,
            "goose": 49318
          },
          "ratios": {
            "dew": 1.1344,
            "c": 1.0,
            "rust": 1.0416,
            "zig": 0.9923,
            "goose": 2.1948
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0064,
          "c": 1.0,
          "rust": 1.3162,
          "zig": 1.0161,
          "goose": 1.4439
        },
        "idiomatic": {
          "dew": 0.9775,
          "c": 1.0,
          "rust": 1.5389,
          "zig": 1.0363,
          "goose": 1.3449
        },
        "optimized": {
          "dew": 1.0362,
          "c": 1.0,
          "rust": 1.1258,
          "zig": 0.9963,
          "goose": 1.5502
        }
      },
      "buildMs": {
        "dew": 8.8,
        "c": 296.4,
        "rust": 1737.8,
        "zig": 518.9,
        "goose": 336.8
      },
      "binKiB": {
        "dew": 159.4,
        "c": 25.2,
        "rust": 1972.7,
        "zig": 1136.3,
        "goose": 87.2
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
            "dew": 51848,
            "c": 276706,
            "rust": 381290,
            "zig": 305831,
            "goose": 228089
          },
          "ratios": {
            "dew": 0.1874,
            "c": 1.0,
            "rust": 1.378,
            "zig": 1.1053,
            "goose": 0.8243
          }
        },
        {
          "name": "knapsack_dp",
          "variant": "optimized",
          "ns": {
            "dew": 44200,
            "c": 42479,
            "rust": 39556,
            "zig": 39889,
            "goose": 148136
          },
          "ratios": {
            "dew": 1.0405,
            "c": 1.0,
            "rust": 0.9312,
            "zig": 0.939,
            "goose": 3.4873
          }
        },
        {
          "name": "edit_distance",
          "variant": "idiomatic",
          "ns": {
            "dew": 314772,
            "c": 537936,
            "rust": 524235,
            "zig": 506403,
            "goose": 279016
          },
          "ratios": {
            "dew": 0.5851,
            "c": 1.0,
            "rust": 0.9745,
            "zig": 0.9414,
            "goose": 0.5187
          }
        },
        {
          "name": "edit_distance",
          "variant": "optimized",
          "ns": {
            "dew": 12930,
            "c": 11735,
            "rust": 11450,
            "zig": 11934,
            "goose": 11723
          },
          "ratios": {
            "dew": 1.1018,
            "c": 1.0,
            "rust": 0.9757,
            "zig": 1.017,
            "goose": 0.999
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "idiomatic",
          "ns": {
            "dew": 34050521,
            "c": 26061782,
            "rust": 26999843,
            "zig": 26970387,
            "goose": 26255365
          },
          "ratios": {
            "dew": 1.3065,
            "c": 1.0,
            "rust": 1.036,
            "zig": 1.0349,
            "goose": 1.0074
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "optimized",
          "ns": {
            "dew": 2015992,
            "c": 1665282,
            "rust": 1672652,
            "zig": 1849540,
            "goose": 1620025
          },
          "ratios": {
            "dew": 1.2106,
            "c": 1.0,
            "rust": 1.0044,
            "zig": 1.1106,
            "goose": 0.9728
          }
        },
        {
          "name": "astar_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 1264393,
            "c": 1444062,
            "rust": 1037452,
            "zig": 1600523,
            "goose": 1336557
          },
          "ratios": {
            "dew": 0.8756,
            "c": 1.0,
            "rust": 0.7184,
            "zig": 1.1083,
            "goose": 0.9256
          }
        },
        {
          "name": "astar_grid",
          "variant": "optimized",
          "ns": {
            "dew": 933363,
            "c": 870240,
            "rust": 835561,
            "zig": 817509,
            "goose": 890344
          },
          "ratios": {
            "dew": 1.0725,
            "c": 1.0,
            "rust": 0.9602,
            "zig": 0.9394,
            "goose": 1.0231
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8108,
          "c": 1.0,
          "rust": 0.9836,
          "zig": 1.0219,
          "goose": 1.0413
        },
        "idiomatic": {
          "dew": 0.5951,
          "c": 1.0,
          "rust": 0.9999,
          "zig": 1.0452,
          "goose": 0.7946
        },
        "optimized": {
          "dew": 1.1046,
          "c": 1.0,
          "rust": 0.9675,
          "zig": 0.9991,
          "goose": 1.3646
        }
      },
      "buildMs": {
        "dew": 9.4,
        "c": 321.1,
        "rust": 1735.1,
        "zig": 598.5,
        "goose": 367.5
      },
      "binKiB": {
        "dew": 291.6,
        "c": 33.6,
        "rust": 1978.0,
        "zig": 1157.4,
        "goose": 91.3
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
            "dew": 2476122,
            "c": 2316522,
            "rust": 2412666,
            "zig": 2242171,
            "goose": 2275969
          },
          "ratios": {
            "dew": 1.0689,
            "c": 1.0,
            "rust": 1.0415,
            "zig": 0.9679,
            "goose": 0.9825
          }
        },
        {
          "name": "huffman_codec",
          "variant": "optimized",
          "ns": {
            "dew": 369315,
            "c": 366395,
            "rust": 416196,
            "zig": 399147,
            "goose": 435728
          },
          "ratios": {
            "dew": 1.008,
            "c": 1.0,
            "rust": 1.1359,
            "zig": 1.0894,
            "goose": 1.1892
          }
        },
        {
          "name": "hex_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 404530,
            "c": 3130354,
            "rust": 3562862,
            "zig": 3339980,
            "goose": 3219755
          },
          "ratios": {
            "dew": 0.1292,
            "c": 1.0,
            "rust": 1.1382,
            "zig": 1.067,
            "goose": 1.0286
          }
        },
        {
          "name": "hex_codec",
          "variant": "optimized",
          "ns": {
            "dew": 182503,
            "c": 388152,
            "rust": 403557,
            "zig": 449491,
            "goose": 427157
          },
          "ratios": {
            "dew": 0.4702,
            "c": 1.0,
            "rust": 1.0397,
            "zig": 1.158,
            "goose": 1.1005
          }
        },
        {
          "name": "glob_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 50057925,
            "c": 80033455,
            "rust": 79268879,
            "zig": 64440088,
            "goose": 83357255
          },
          "ratios": {
            "dew": 0.6255,
            "c": 1.0,
            "rust": 0.9904,
            "zig": 0.8052,
            "goose": 1.0415
          }
        },
        {
          "name": "glob_match",
          "variant": "optimized",
          "ns": {
            "dew": 1400113,
            "c": 1472549,
            "rust": 1185393,
            "zig": 1323971,
            "goose": 1245303
          },
          "ratios": {
            "dew": 0.9508,
            "c": 1.0,
            "rust": 0.805,
            "zig": 0.8991,
            "goose": 0.8457
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 3653853,
            "c": 2987418,
            "rust": 3281130,
            "zig": 3294695,
            "goose": 4612597
          },
          "ratios": {
            "dew": 1.2231,
            "c": 1.0,
            "rust": 1.0983,
            "zig": 1.1029,
            "goose": 1.544
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "optimized",
          "ns": {
            "dew": 83526,
            "c": 79908,
            "rust": 107438,
            "zig": 103351,
            "goose": 104438
          },
          "ratios": {
            "dew": 1.0453,
            "c": 1.0,
            "rust": 1.3445,
            "zig": 1.2934,
            "goose": 1.307
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6873,
          "c": 1.0,
          "rust": 1.0645,
          "zig": 1.0378,
          "goose": 1.1128
        },
        "idiomatic": {
          "dew": 0.5701,
          "c": 1.0,
          "rust": 1.0656,
          "zig": 0.9786,
          "goose": 1.1291
        },
        "optimized": {
          "dew": 0.8285,
          "c": 1.0,
          "rust": 1.0633,
          "zig": 1.1005,
          "goose": 1.0967
        }
      },
      "buildMs": {
        "dew": 11.5,
        "c": 252.8,
        "rust": 1838.5,
        "zig": 740.2,
        "goose": 565.7
      },
      "binKiB": {
        "dew": 187.4,
        "c": 38.4,
        "rust": 1983.9,
        "zig": 1194.3,
        "goose": 108.0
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
            "dew": 1474902,
            "c": 3286793,
            "rust": 1426900,
            "zig": 3242988,
            "goose": 1669245
          },
          "ratios": {
            "dew": 0.4487,
            "c": 1.0,
            "rust": 0.4341,
            "zig": 0.9867,
            "goose": 0.5079
          }
        },
        {
          "name": "convex_hull",
          "variant": "optimized",
          "ns": {
            "dew": 50433,
            "c": 205474,
            "rust": 203274,
            "zig": 233504,
            "goose": 223644
          },
          "ratios": {
            "dew": 0.2454,
            "c": 1.0,
            "rust": 0.9893,
            "zig": 1.1364,
            "goose": 1.0884
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "idiomatic",
          "ns": {
            "dew": 249496,
            "c": 1519574,
            "rust": 2183690,
            "zig": 1752541,
            "goose": 1828382
          },
          "ratios": {
            "dew": 0.1642,
            "c": 1.0,
            "rust": 1.437,
            "zig": 1.1533,
            "goose": 1.2032
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "optimized",
          "ns": {
            "dew": 18642,
            "c": 16781,
            "rust": 19156,
            "zig": 19008,
            "goose": 19645
          },
          "ratios": {
            "dew": 1.1109,
            "c": 1.0,
            "rust": 1.1415,
            "zig": 1.1327,
            "goose": 1.1707
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "idiomatic",
          "ns": {
            "dew": 34995414,
            "c": 29286286,
            "rust": 33321643,
            "zig": 28633230,
            "goose": 27523356
          },
          "ratios": {
            "dew": 1.1949,
            "c": 1.0,
            "rust": 1.1378,
            "zig": 0.9777,
            "goose": 0.9398
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "optimized",
          "ns": {
            "dew": 1397736,
            "c": 1486261,
            "rust": 1422340,
            "zig": 1512650,
            "goose": 1430451
          },
          "ratios": {
            "dew": 0.9404,
            "c": 1.0,
            "rust": 0.957,
            "zig": 1.0178,
            "goose": 0.9624
          }
        },
        {
          "name": "triangle_raster",
          "variant": "idiomatic",
          "ns": {
            "dew": 621349,
            "c": 978366,
            "rust": 1581905,
            "zig": 1673756,
            "goose": 1545280
          },
          "ratios": {
            "dew": 0.6351,
            "c": 1.0,
            "rust": 1.6169,
            "zig": 1.7108,
            "goose": 1.5794
          }
        },
        {
          "name": "triangle_raster",
          "variant": "optimized",
          "ns": {
            "dew": 333775,
            "c": 316858,
            "rust": 309464,
            "zig": 309558,
            "goose": 843976
          },
          "ratios": {
            "dew": 1.0534,
            "c": 1.0,
            "rust": 0.9767,
            "zig": 0.977,
            "goose": 2.6636
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.5921,
          "c": 1.0,
          "rust": 1.0243,
          "zig": 1.1177,
          "goose": 1.1454
        },
        "idiomatic": {
          "dew": 0.4863,
          "c": 1.0,
          "rust": 1.035,
          "zig": 1.1746,
          "goose": 0.9759
        },
        "optimized": {
          "dew": 0.7209,
          "c": 1.0,
          "rust": 1.0136,
          "zig": 1.0637,
          "goose": 1.3444
        }
      },
      "buildMs": {
        "dew": 50.0,
        "c": 359.3,
        "rust": 1818.5,
        "zig": 9134.3,
        "goose": 610.4
      },
      "binKiB": {
        "dew": 251.4,
        "c": 38.2,
        "rust": 1987.2,
        "zig": 4138.5,
        "goose": 103.5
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
            "dew": 936107,
            "c": 994129,
            "rust": 1046606,
            "zig": 989118,
            "goose": 1060479
          },
          "ratios": {
            "dew": 0.9416,
            "c": 1.0,
            "rust": 1.0528,
            "zig": 0.995,
            "goose": 1.0667
          }
        },
        {
          "name": "bigint_mul",
          "variant": "optimized",
          "ns": {
            "dew": 271058,
            "c": 349050,
            "rust": 344306,
            "zig": 308891,
            "goose": 508177
          },
          "ratios": {
            "dew": 0.7766,
            "c": 1.0,
            "rust": 0.9864,
            "zig": 0.8849,
            "goose": 1.4559
          }
        },
        {
          "name": "game_of_life",
          "variant": "idiomatic",
          "ns": {
            "dew": 1856422,
            "c": 13123871,
            "rust": 25506749,
            "zig": 17576750,
            "goose": 13028501
          },
          "ratios": {
            "dew": 0.1415,
            "c": 1.0,
            "rust": 1.9435,
            "zig": 1.3393,
            "goose": 0.9927
          }
        },
        {
          "name": "game_of_life",
          "variant": "optimized",
          "ns": {
            "dew": 55506,
            "c": 96844,
            "rust": 91913,
            "zig": 93021,
            "goose": 431368
          },
          "ratios": {
            "dew": 0.5731,
            "c": 1.0,
            "rust": 0.9491,
            "zig": 0.9605,
            "goose": 4.4543
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "idiomatic",
          "ns": {
            "dew": 2347748,
            "c": 1666534,
            "rust": 2763292,
            "zig": 1860663,
            "goose": 3527565
          },
          "ratios": {
            "dew": 1.4088,
            "c": 1.0,
            "rust": 1.6581,
            "zig": 1.1165,
            "goose": 2.1167
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "optimized",
          "ns": {
            "dew": 568389,
            "c": 544402,
            "rust": 544413,
            "zig": 532933,
            "goose": 1185613
          },
          "ratios": {
            "dew": 1.0441,
            "c": 1.0,
            "rust": 1.0,
            "zig": 0.9789,
            "goose": 2.1778
          }
        },
        {
          "name": "bloom_filter",
          "variant": "idiomatic",
          "ns": {
            "dew": 641941,
            "c": 1221180,
            "rust": 1194686,
            "zig": 1179206,
            "goose": 1297188
          },
          "ratios": {
            "dew": 0.5257,
            "c": 1.0,
            "rust": 0.9783,
            "zig": 0.9656,
            "goose": 1.0622
          }
        },
        {
          "name": "bloom_filter",
          "variant": "optimized",
          "ns": {
            "dew": 640834,
            "c": 554305,
            "rust": 579759,
            "zig": 659961,
            "goose": 704183
          },
          "ratios": {
            "dew": 1.1561,
            "c": 1.0,
            "rust": 1.0459,
            "zig": 1.1906,
            "goose": 1.2704
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6927,
          "c": 1.0,
          "rust": 1.1587,
          "zig": 1.0451,
          "goose": 1.5989
        },
        "idiomatic": {
          "dew": 0.5605,
          "c": 1.0,
          "rust": 1.3497,
          "zig": 1.0948,
          "goose": 1.2422
        },
        "optimized": {
          "dew": 0.8561,
          "c": 1.0,
          "rust": 0.9947,
          "zig": 0.9976,
          "goose": 2.0581
        }
      },
      "buildMs": {
        "dew": 10.6,
        "c": 429.6,
        "rust": 1837.1,
        "zig": 694.8,
        "goose": 374.3
      },
      "binKiB": {
        "dew": 175.4,
        "c": 38.0,
        "rust": 1980.6,
        "zig": 1187.2,
        "goose": 99.3
      }
    }
  ]
};

// Generated from build/benchmarks/results_aarch64.json (99 cases, 12 suites, OnePlus 8 5G Cortex-A77 CPU 7).
export const BENCHMARKS_AARCH64: BenchmarkDataset = {
  "cpu": "Snapdragon 865 \u00b7 Cortex-A77 (Android)",
  "resultsFile": "RESULTS_AARCH64.md",
  "totalCases": 99,
  "idiomaticCases": 51,
  "optimizedCases": 48,
  "summary": {
    "all": {
      "dew": 0.8887,
      "c": 1.0,
      "rust": 1.1152,
      "zig": 0.9499,
      "goose": 0.7232
    },
    "idiomatic": {
      "dew": 0.977,
      "c": 1.0,
      "rust": 1.0514,
      "zig": 1.069,
      "goose": 0.9136
    },
    "optimized": {
      "dew": 0.8035,
      "c": 1.0,
      "rust": 1.1872,
      "zig": 0.8378,
      "goose": 0.5641
    }
  },
  "buildSummary": {
    "medianCompileMs": {
      "dew": 13.1,
      "c": 21.1,
      "rust": 1803.2,
      "zig": 663.6,
      "goose": 473.5
    },
    "medianBinKiB": {
      "dew": 266.0,
      "c": 1444.3,
      "rust": 2214.7,
      "zig": 1241.2,
      "goose": 2157.5
    },
    "selfHost": [
      {
        "target": "x86_64 rel",
        "time": "440.9 ms",
        "rss": "26.1 MiB"
      },
      {
        "target": "x86_64 dbg",
        "time": "182.1 ms",
        "rss": "16.9 MiB"
      },
      {
        "target": "aarch64",
        "time": "221.8 ms",
        "rss": "22.3 MiB"
      },
      {
        "target": "riscv64",
        "time": "366.0 ms",
        "rss": "24.7 MiB"
      },
      {
        "target": "wasm32",
        "time": "225.7 ms",
        "rss": "19.9 MiB"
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
            "dew": 4370260,
            "c": 3385234,
            "rust": 3804826,
            "zig": 4147708,
            "goose": 4198125
          },
          "ratios": {
            "dew": 1.291,
            "c": 1.0,
            "rust": 1.1239,
            "zig": 1.2252,
            "goose": 1.2401
          }
        },
        {
          "name": "nbody",
          "variant": "optimized",
          "ns": {
            "dew": 4459375,
            "c": 3390169,
            "rust": 3798958,
            "zig": 3145143,
            "goose": 3354505
          },
          "ratios": {
            "dew": 1.3154,
            "c": 1.0,
            "rust": 1.1206,
            "zig": 0.9277,
            "goose": 0.9895
          }
        },
        {
          "name": "mandelbrot",
          "variant": "idiomatic",
          "ns": {
            "dew": 12865573,
            "c": 12331979,
            "rust": 13856510,
            "zig": 13895364,
            "goose": 13889687
          },
          "ratios": {
            "dew": 1.0433,
            "c": 1.0,
            "rust": 1.1236,
            "zig": 1.1268,
            "goose": 1.1263
          }
        },
        {
          "name": "mandelbrot",
          "variant": "optimized",
          "ns": {
            "dew": 1146128,
            "c": 1487615,
            "rust": 1234659,
            "zig": 969788,
            "goose": 931631
          },
          "ratios": {
            "dew": 0.7704,
            "c": 1.0,
            "rust": 0.83,
            "zig": 0.6519,
            "goose": 0.6263
          }
        },
        {
          "name": "matmul",
          "variant": "idiomatic",
          "ns": {
            "dew": 3074335,
            "c": 3027031,
            "rust": 3028945,
            "zig": 3031536,
            "goose": 3144414
          },
          "ratios": {
            "dew": 1.0156,
            "c": 1.0,
            "rust": 1.0006,
            "zig": 1.0015,
            "goose": 1.0388
          }
        },
        {
          "name": "matmul",
          "variant": "optimized",
          "ns": {
            "dew": 662495,
            "c": 3026497,
            "rust": 3028541,
            "zig": 228570,
            "goose": 424113
          },
          "ratios": {
            "dew": 0.2189,
            "c": 1.0,
            "rust": 1.0007,
            "zig": 0.0755,
            "goose": 0.1401
          }
        },
        {
          "name": "spectral_norm",
          "variant": "idiomatic",
          "ns": {
            "dew": 11312708,
            "c": 11312239,
            "rust": 11614271,
            "zig": 11633958,
            "goose": 11895677
          },
          "ratios": {
            "dew": 1.0,
            "c": 1.0,
            "rust": 1.0267,
            "zig": 1.0284,
            "goose": 1.0516
          }
        },
        {
          "name": "spectral_norm",
          "variant": "optimized",
          "ns": {
            "dew": 3547448,
            "c": 11311823,
            "rust": 11608438,
            "zig": 11300052,
            "goose": 11322031
          },
          "ratios": {
            "dew": 0.3136,
            "c": 1.0,
            "rust": 1.0262,
            "zig": 0.999,
            "goose": 1.0009
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "idiomatic",
          "ns": {
            "dew": 988427,
            "c": 955194,
            "rust": 1026075,
            "zig": 984534,
            "goose": 1081430
          },
          "ratios": {
            "dew": 1.0348,
            "c": 1.0,
            "rust": 1.0742,
            "zig": 1.0307,
            "goose": 1.1322
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "optimized",
          "ns": {
            "dew": 845352,
            "c": 954864,
            "rust": 1026313,
            "zig": 448837,
            "goose": 576595
          },
          "ratios": {
            "dew": 0.8853,
            "c": 1.0,
            "rust": 1.0748,
            "zig": 0.4701,
            "goose": 0.6039
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7835,
          "c": 1.0,
          "rust": 1.0365,
          "zig": 0.7075,
          "goose": 0.7866
        },
        "idiomatic": {
          "dew": 1.072,
          "c": 1.0,
          "rust": 1.0686,
          "zig": 1.0795,
          "goose": 1.1155
        },
        "optimized": {
          "dew": 0.5727,
          "c": 1.0,
          "rust": 1.0053,
          "zig": 0.4637,
          "goose": 0.5546
        }
      },
      "buildMs": {
        "dew": 11.2,
        "c": 21.2,
        "rust": 1794.2,
        "zig": 642.1,
        "goose": 421.8
      },
      "binKiB": {
        "dew": 266.0,
        "c": 1438.1,
        "rust": 2214.6,
        "zig": 1237.0,
        "goose": 2130.5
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
            "dew": 3016354,
            "c": 2952031,
            "rust": 2559323,
            "zig": 2776927,
            "goose": 2126875
          },
          "ratios": {
            "dew": 1.0218,
            "c": 1.0,
            "rust": 0.867,
            "zig": 0.9407,
            "goose": 0.7205
          }
        },
        {
          "name": "sieve",
          "variant": "optimized",
          "ns": {
            "dew": 449552,
            "c": 679348,
            "rust": 2533448,
            "zig": 564327,
            "goose": 823832
          },
          "ratios": {
            "dew": 0.6617,
            "c": 1.0,
            "rust": 3.7292,
            "zig": 0.8307,
            "goose": 1.2127
          }
        },
        {
          "name": "sha256",
          "variant": "idiomatic",
          "ns": {
            "dew": 1262665,
            "c": 1062143,
            "rust": 1058645,
            "zig": 1029129,
            "goose": 1049609
          },
          "ratios": {
            "dew": 1.1888,
            "c": 1.0,
            "rust": 0.9967,
            "zig": 0.9689,
            "goose": 0.9882
          }
        },
        {
          "name": "sha256",
          "variant": "optimized",
          "ns": {
            "dew": 1197788,
            "c": 846001,
            "rust": 1111490,
            "zig": 830865,
            "goose": 869537
          },
          "ratios": {
            "dew": 1.4158,
            "c": 1.0,
            "rust": 1.3138,
            "zig": 0.9821,
            "goose": 1.0278
          }
        },
        {
          "name": "chacha20",
          "variant": "idiomatic",
          "ns": {
            "dew": 2626937,
            "c": 1810898,
            "rust": 1807194,
            "zig": 1803489,
            "goose": 1822018
          },
          "ratios": {
            "dew": 1.4506,
            "c": 1.0,
            "rust": 0.998,
            "zig": 0.9959,
            "goose": 1.0061
          }
        },
        {
          "name": "chacha20",
          "variant": "optimized",
          "ns": {
            "dew": 2502739,
            "c": 1810885,
            "rust": 1807532,
            "zig": 1243424,
            "goose": 1413927
          },
          "ratios": {
            "dew": 1.3821,
            "c": 1.0,
            "rust": 0.9981,
            "zig": 0.6866,
            "goose": 0.7808
          }
        },
        {
          "name": "fft",
          "variant": "idiomatic",
          "ns": {
            "dew": 279049,
            "c": 241981,
            "rust": 260375,
            "zig": 262904,
            "goose": 270937
          },
          "ratios": {
            "dew": 1.1532,
            "c": 1.0,
            "rust": 1.076,
            "zig": 1.0865,
            "goose": 1.1197
          }
        },
        {
          "name": "fft",
          "variant": "optimized",
          "ns": {
            "dew": 167261,
            "c": 109678,
            "rust": 260338,
            "zig": 100352,
            "goose": 169477
          },
          "ratios": {
            "dew": 1.525,
            "c": 1.0,
            "rust": 2.3737,
            "zig": 0.915,
            "goose": 1.5452
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.1897,
          "c": 1.0,
          "rust": 1.346,
          "zig": 0.9183,
          "goose": 1.0237
        },
        "idiomatic": {
          "dew": 1.1939,
          "c": 1.0,
          "rust": 0.9815,
          "zig": 0.9965,
          "goose": 0.9464
        },
        "optimized": {
          "dew": 1.1854,
          "c": 1.0,
          "rust": 1.8458,
          "zig": 0.8461,
          "goose": 1.1074
        }
      },
      "buildMs": {
        "dew": 14.1,
        "c": 20.2,
        "rust": 1730.6,
        "zig": 627.3,
        "goose": 503.7
      },
      "binKiB": {
        "dew": 266.0,
        "c": 1463.4,
        "rust": 2203.7,
        "zig": 1231.8,
        "goose": 2152.5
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
            "dew": 196175,
            "c": 182095,
            "rust": 128937,
            "zig": 104835,
            "goose": 233528
          },
          "ratios": {
            "dew": 1.0773,
            "c": 1.0,
            "rust": 0.7081,
            "zig": 0.5757,
            "goose": 1.2825
          }
        },
        {
          "name": "json_parse",
          "variant": "optimized",
          "ns": {
            "dew": 161211,
            "c": 182449,
            "rust": 128856,
            "zig": 130459,
            "goose": 92737
          },
          "ratios": {
            "dew": 0.8836,
            "c": 1.0,
            "rust": 0.7063,
            "zig": 0.715,
            "goose": 0.5083
          }
        },
        {
          "name": "csv_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 896295,
            "c": 791628,
            "rust": 867322,
            "zig": 808261,
            "goose": 789232
          },
          "ratios": {
            "dew": 1.1322,
            "c": 1.0,
            "rust": 1.0956,
            "zig": 1.021,
            "goose": 0.997
          }
        },
        {
          "name": "csv_parse",
          "variant": "optimized",
          "ns": {
            "dew": 864157,
            "c": 790570,
            "rust": 867772,
            "zig": 684781,
            "goose": 711552
          },
          "ratios": {
            "dew": 1.0931,
            "c": 1.0,
            "rust": 1.0977,
            "zig": 0.8662,
            "goose": 0.9
          }
        },
        {
          "name": "base64",
          "variant": "idiomatic",
          "ns": {
            "dew": 354534,
            "c": 335986,
            "rust": 394437,
            "zig": 338723,
            "goose": 408903
          },
          "ratios": {
            "dew": 1.0552,
            "c": 1.0,
            "rust": 1.174,
            "zig": 1.0081,
            "goose": 1.217
          }
        },
        {
          "name": "base64",
          "variant": "optimized",
          "ns": {
            "dew": 265515,
            "c": 246700,
            "rust": 246009,
            "zig": 273796,
            "goose": 304594
          },
          "ratios": {
            "dew": 1.0763,
            "c": 1.0,
            "rust": 0.9972,
            "zig": 1.1098,
            "goose": 1.2347
          }
        },
        {
          "name": "lz_compress",
          "variant": "idiomatic",
          "ns": {
            "dew": 404977,
            "c": 336202,
            "rust": 383531,
            "zig": 336400,
            "goose": 412060
          },
          "ratios": {
            "dew": 1.2046,
            "c": 1.0,
            "rust": 1.1408,
            "zig": 1.0006,
            "goose": 1.2256
          }
        },
        {
          "name": "lz_compress",
          "variant": "optimized",
          "ns": {
            "dew": 293581,
            "c": 235135,
            "rust": 234411,
            "zig": 233843,
            "goose": 355562
          },
          "ratios": {
            "dew": 1.2486,
            "c": 1.0,
            "rust": 0.9969,
            "zig": 0.9945,
            "goose": 1.5122
          }
        },
        {
          "name": "expr_eval",
          "variant": "idiomatic",
          "ns": {
            "dew": 789476,
            "c": 566441,
            "rust": 585116,
            "zig": 492748,
            "goose": 651184
          },
          "ratios": {
            "dew": 1.3937,
            "c": 1.0,
            "rust": 1.033,
            "zig": 0.8699,
            "goose": 1.1496
          }
        },
        {
          "name": "expr_eval",
          "variant": "optimized",
          "ns": {
            "dew": 636814,
            "c": 494919,
            "rust": 487408,
            "zig": 437428,
            "goose": 499734
          },
          "ratios": {
            "dew": 1.2867,
            "c": 1.0,
            "rust": 0.9848,
            "zig": 0.8838,
            "goose": 1.0097
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.1369,
          "c": 1.0,
          "rust": 0.9797,
          "zig": 0.89,
          "goose": 1.0658
        },
        "idiomatic": {
          "dew": 1.1666,
          "c": 1.0,
          "rust": 1.0142,
          "zig": 0.876,
          "goose": 1.17
        },
        "optimized": {
          "dew": 1.108,
          "c": 1.0,
          "rust": 0.9463,
          "zig": 0.9041,
          "goose": 0.9708
        }
      },
      "buildMs": {
        "dew": 17.4,
        "c": 21.1,
        "rust": 1858.4,
        "zig": 1380.9,
        "goose": 464.8
      },
      "binKiB": {
        "dew": 266.0,
        "c": 1455.3,
        "rust": 2224.3,
        "zig": 1555.1,
        "goose": 2167.0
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
            "dew": 2349229,
            "c": 4591641,
            "rust": 1614062,
            "zig": 4552604,
            "goose": 2034279
          },
          "ratios": {
            "dew": 0.5116,
            "c": 1.0,
            "rust": 0.3515,
            "zig": 0.9915,
            "goose": 0.443
          }
        },
        {
          "name": "sort_u64",
          "variant": "optimized",
          "ns": {
            "dew": 1010688,
            "c": 744094,
            "rust": 751104,
            "zig": 736000,
            "goose": 734343
          },
          "ratios": {
            "dew": 1.3583,
            "c": 1.0,
            "rust": 1.0094,
            "zig": 0.9891,
            "goose": 0.9869
          }
        },
        {
          "name": "sort_u32",
          "variant": "idiomatic",
          "ns": {
            "dew": 2306562,
            "c": 4538871,
            "rust": 1560097,
            "zig": 4317361,
            "goose": 1987254
          },
          "ratios": {
            "dew": 0.5082,
            "c": 1.0,
            "rust": 0.3437,
            "zig": 0.9512,
            "goose": 0.4378
          }
        },
        {
          "name": "sort_u32",
          "variant": "optimized",
          "ns": {
            "dew": 1001566,
            "c": 642206,
            "rust": 639934,
            "zig": 642538,
            "goose": 634024
          },
          "ratios": {
            "dew": 1.5596,
            "c": 1.0,
            "rust": 0.9965,
            "zig": 1.0005,
            "goose": 0.9873
          }
        },
        {
          "name": "binary_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 9344219,
            "c": 9466666,
            "rust": 9314375,
            "zig": 9493125,
            "goose": 9526145
          },
          "ratios": {
            "dew": 0.9871,
            "c": 1.0,
            "rust": 0.9839,
            "zig": 1.0028,
            "goose": 1.0063
          }
        },
        {
          "name": "binary_search",
          "variant": "optimized",
          "ns": {
            "dew": 1433530,
            "c": 4245833,
            "rust": 3888541,
            "zig": 4019253,
            "goose": 2928854
          },
          "ratios": {
            "dew": 0.3376,
            "c": 1.0,
            "rust": 0.9158,
            "zig": 0.9466,
            "goose": 0.6898
          }
        },
        {
          "name": "string_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 3256914,
            "c": 4693958,
            "rust": 5947474,
            "zig": 4106215,
            "goose": 3418763
          },
          "ratios": {
            "dew": 0.6939,
            "c": 1.0,
            "rust": 1.267,
            "zig": 0.8748,
            "goose": 0.7283
          }
        },
        {
          "name": "string_search",
          "variant": "optimized",
          "ns": {
            "dew": 1118463,
            "c": 5072995,
            "rust": 5720703,
            "zig": 2562520,
            "goose": 8286511
          },
          "ratios": {
            "dew": 0.2205,
            "c": 1.0,
            "rust": 1.1277,
            "zig": 0.5051,
            "goose": 1.6335
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6398,
          "c": 1.0,
          "rust": 0.7931,
          "zig": 0.8894,
          "goose": 0.7928
        },
        "idiomatic": {
          "dew": 0.6496,
          "c": 1.0,
          "rust": 0.623,
          "zig": 0.9537,
          "goose": 0.614
        },
        "optimized": {
          "dew": 0.6302,
          "c": 1.0,
          "rust": 1.0096,
          "zig": 0.8294,
          "goose": 1.0236
        }
      },
      "buildMs": {
        "dew": 45.6,
        "c": 20.0,
        "rust": 1812.1,
        "zig": 843.6,
        "goose": 446.5
      },
      "binKiB": {
        "dew": 461.6,
        "c": 1438.0,
        "rust": 2219.7,
        "zig": 1245.5,
        "goose": 2156.0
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
            "dew": 1169583,
            "c": 900716,
            "rust": 1457882,
            "zig": 1079270,
            "goose": 1056843
          },
          "ratios": {
            "dew": 1.2985,
            "c": 1.0,
            "rust": 1.6186,
            "zig": 1.1982,
            "goose": 1.1733
          }
        },
        {
          "name": "dijkstra",
          "variant": "optimized",
          "ns": {
            "dew": 401876,
            "c": 591685,
            "rust": 575033,
            "zig": 586666,
            "goose": 603677
          },
          "ratios": {
            "dew": 0.6792,
            "c": 1.0,
            "rust": 0.9719,
            "zig": 0.9915,
            "goose": 1.0203
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "idiomatic",
          "ns": {
            "dew": 1761399,
            "c": 2803958,
            "rust": 1183718,
            "zig": 2912278,
            "goose": 1400432
          },
          "ratios": {
            "dew": 0.6282,
            "c": 1.0,
            "rust": 0.4222,
            "zig": 1.0386,
            "goose": 0.4994
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "optimized",
          "ns": {
            "dew": 454227,
            "c": 385214,
            "rust": 375243,
            "zig": 379026,
            "goose": 422783
          },
          "ratios": {
            "dew": 1.1792,
            "c": 1.0,
            "rust": 0.9741,
            "zig": 0.9839,
            "goose": 1.0975
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "idiomatic",
          "ns": {
            "dew": 870725,
            "c": 644059,
            "rust": 863524,
            "zig": 634257,
            "goose": 573888
          },
          "ratios": {
            "dew": 1.3519,
            "c": 1.0,
            "rust": 1.3408,
            "zig": 0.9848,
            "goose": 0.891
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "optimized",
          "ns": {
            "dew": 420341,
            "c": 365460,
            "rust": 374630,
            "zig": 375415,
            "goose": 399500
          },
          "ratios": {
            "dew": 1.1502,
            "c": 1.0,
            "rust": 1.0251,
            "zig": 1.0272,
            "goose": 1.0931
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0026,
          "c": 1.0,
          "rust": 0.9806,
          "zig": 1.0349,
          "goose": 0.9281
        },
        "idiomatic": {
          "dew": 1.0331,
          "c": 1.0,
          "rust": 0.9712,
          "zig": 1.0702,
          "goose": 0.8053
        },
        "optimized": {
          "dew": 0.973,
          "c": 1.0,
          "rust": 0.9901,
          "zig": 1.0007,
          "goose": 1.0697
        }
      },
      "buildMs": {
        "dew": 42.9,
        "c": 21.2,
        "rust": 1725.5,
        "zig": 678.0,
        "goose": 502.5
      },
      "binKiB": {
        "dew": 330.0,
        "c": 1440.5,
        "rust": 2205.6,
        "zig": 1271.7,
        "goose": 2134.7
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
            "dew": 4710104,
            "c": 4835886,
            "rust": 2823385,
            "zig": 6001667,
            "goose": 3340468
          },
          "ratios": {
            "dew": 0.974,
            "c": 1.0,
            "rust": 0.5838,
            "zig": 1.2411,
            "goose": 0.6908
          }
        },
        {
          "name": "hashmap_u64",
          "variant": "optimized",
          "ns": {
            "dew": 3264974,
            "c": 1901744,
            "rust": 1877395,
            "zig": 1858791,
            "goose": 1873177
          },
          "ratios": {
            "dew": 1.7168,
            "c": 1.0,
            "rust": 0.9872,
            "zig": 0.9774,
            "goose": 0.985
          }
        },
        {
          "name": "hashmap_str",
          "variant": "idiomatic",
          "ns": {
            "dew": 1091927,
            "c": 684769,
            "rust": 2697364,
            "zig": 650934,
            "goose": 419390
          },
          "ratios": {
            "dew": 1.5946,
            "c": 1.0,
            "rust": 3.9391,
            "zig": 0.9506,
            "goose": 0.6125
          }
        },
        {
          "name": "hashmap_str",
          "variant": "optimized",
          "ns": {
            "dew": 239036,
            "c": 252926,
            "rust": 232231,
            "zig": 231385,
            "goose": 252060
          },
          "ratios": {
            "dew": 0.9451,
            "c": 1.0,
            "rust": 0.9182,
            "zig": 0.9148,
            "goose": 0.9966
          }
        },
        {
          "name": "btree_ordered",
          "variant": "stdlib",
          "ns": {
            "dew": 6092057,
            "c": 5169792,
            "rust": 6156250,
            "zig": 5109948,
            "goose": 5422708
          },
          "ratios": {
            "dew": 1.1784,
            "c": 1.0,
            "rust": 1.1908,
            "zig": 0.9884,
            "goose": 1.0489
          }
        },
        {
          "name": "bitset_ops",
          "variant": "idiomatic",
          "ns": {
            "dew": 4844687,
            "c": 4044010,
            "rust": 3148880,
            "zig": 4154219,
            "goose": 4071354
          },
          "ratios": {
            "dew": 1.198,
            "c": 1.0,
            "rust": 0.7787,
            "zig": 1.0273,
            "goose": 1.0068
          }
        },
        {
          "name": "bitset_ops",
          "variant": "optimized",
          "ns": {
            "dew": 9973,
            "c": 653251,
            "rust": 3130052,
            "zig": 723919,
            "goose": 761278
          },
          "ratios": {
            "dew": 0.0153,
            "c": 1.0,
            "rust": 4.7915,
            "zig": 1.1082,
            "goose": 1.1654
          }
        },
        {
          "name": "lru_cache",
          "variant": "stdlib",
          "ns": {
            "dew": 1440306,
            "c": 756544,
            "rust": 1308963,
            "zig": 3713142,
            "goose": 1132845
          },
          "ratios": {
            "dew": 1.9038,
            "c": 1.0,
            "rust": 1.7302,
            "zig": 4.908,
            "goose": 1.4974
          }
        },
        {
          "name": "fenwick_tree",
          "variant": "stdlib",
          "ns": {
            "dew": 3932014,
            "c": 2933424,
            "rust": 3140182,
            "zig": 2941145,
            "goose": 3075846
          },
          "ratios": {
            "dew": 1.3404,
            "c": 1.0,
            "rust": 1.0705,
            "zig": 1.0026,
            "goose": 1.0486
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8029,
          "c": 1.0,
          "rust": 1.3714,
          "zig": 1.2166,
          "goose": 0.9758
        },
        "idiomatic": {
          "dew": 1.3324,
          "c": 1.0,
          "rust": 1.2573,
          "zig": 1.344,
          "goose": 0.9426
        },
        "optimized": {
          "dew": 0.2915,
          "c": 1.0,
          "rust": 1.6316,
          "zig": 0.997,
          "goose": 1.0458
        }
      },
      "buildMs": {
        "dew": 12.2,
        "c": 21.6,
        "rust": 2109.8,
        "zig": 863.5,
        "goose": 492.0
      },
      "binKiB": {
        "dew": 334.2,
        "c": 1460.3,
        "rust": 2248.3,
        "zig": 1291.2,
        "goose": 2169.2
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
            "dew": 343290,
            "c": 359118,
            "rust": 717586,
            "zig": 571250,
            "goose": 332235
          },
          "ratios": {
            "dew": 0.9559,
            "c": 1.0,
            "rust": 1.9982,
            "zig": 1.5907,
            "goose": 0.9251
          }
        },
        {
          "name": "lu_solve",
          "variant": "optimized",
          "ns": {
            "dew": 417835,
            "c": 386507,
            "rust": 714762,
            "zig": 268793,
            "goose": 298303
          },
          "ratios": {
            "dew": 1.0811,
            "c": 1.0,
            "rust": 1.8493,
            "zig": 0.6954,
            "goose": 0.7718
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "idiomatic",
          "ns": {
            "dew": 567028,
            "c": 660771,
            "rust": 615460,
            "zig": 1354924,
            "goose": 565101
          },
          "ratios": {
            "dew": 0.8581,
            "c": 1.0,
            "rust": 0.9314,
            "zig": 2.0505,
            "goose": 0.8552
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "optimized",
          "ns": {
            "dew": 468413,
            "c": 384371,
            "rust": 615978,
            "zig": 377498,
            "goose": 396830
          },
          "ratios": {
            "dew": 1.2186,
            "c": 1.0,
            "rust": 1.6026,
            "zig": 0.9821,
            "goose": 1.0324
          }
        },
        {
          "name": "prefix_hist",
          "variant": "idiomatic",
          "ns": {
            "dew": 265434,
            "c": 1565550,
            "rust": 733815,
            "zig": 863437,
            "goose": 259348
          },
          "ratios": {
            "dew": 0.1695,
            "c": 1.0,
            "rust": 0.4687,
            "zig": 0.5515,
            "goose": 0.1657
          }
        },
        {
          "name": "prefix_hist",
          "variant": "optimized",
          "ns": {
            "dew": 202063,
            "c": 181256,
            "rust": 712173,
            "zig": 225327,
            "goose": 181630
          },
          "ratios": {
            "dew": 1.1148,
            "c": 1.0,
            "rust": 3.9291,
            "zig": 1.2431,
            "goose": 1.0021
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "idiomatic",
          "ns": {
            "dew": 3767430,
            "c": 3275312,
            "rust": 4327847,
            "zig": 4325104,
            "goose": 4338420
          },
          "ratios": {
            "dew": 1.1503,
            "c": 1.0,
            "rust": 1.3214,
            "zig": 1.3205,
            "goose": 1.3246
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "optimized",
          "ns": {
            "dew": 3886631,
            "c": 3293515,
            "rust": 4349635,
            "zig": 3097044,
            "goose": 26
          },
          "ratios": {
            "dew": 1.1801,
            "c": 1.0,
            "rust": 1.3207,
            "zig": 0.9403,
            "goose": 0.0
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8518,
          "c": 1.0,
          "rust": 1.4324,
          "zig": 1.0833,
          "goose": 0.1798
        },
        "idiomatic": {
          "dew": 0.6324,
          "c": 1.0,
          "rust": 1.0362,
          "zig": 1.2415,
          "goose": 0.6455
        },
        "optimized": {
          "dew": 1.1474,
          "c": 1.0,
          "rust": 1.9803,
          "zig": 0.9453,
          "goose": 0.0501
        }
      },
      "buildMs": {
        "dew": 11.0,
        "c": 21.7,
        "rust": 1664.4,
        "zig": 532.0,
        "goose": 468.1
      },
      "binKiB": {
        "dew": 266.0,
        "c": 1437.8,
        "rust": 2202.3,
        "zig": 1191.9,
        "goose": 2152.1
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
            "dew": 2612093,
            "c": 2603567,
            "rust": 2598203,
            "zig": 2603906,
            "goose": 2602948
          },
          "ratios": {
            "dew": 1.0033,
            "c": 1.0,
            "rust": 0.9979,
            "zig": 1.0001,
            "goose": 0.9998
          }
        },
        {
          "name": "crc32",
          "variant": "optimized",
          "ns": {
            "dew": 567472,
            "c": 463378,
            "rust": 652808,
            "zig": 461495,
            "goose": 389666
          },
          "ratios": {
            "dew": 1.2246,
            "c": 1.0,
            "rust": 1.4088,
            "zig": 0.9959,
            "goose": 0.8409
          }
        },
        {
          "name": "xxhash64",
          "variant": "idiomatic",
          "ns": {
            "dew": 93163,
            "c": 104593,
            "rust": 663184,
            "zig": 104467,
            "goose": 93240
          },
          "ratios": {
            "dew": 0.8907,
            "c": 1.0,
            "rust": 6.3406,
            "zig": 0.9988,
            "goose": 0.8915
          }
        },
        {
          "name": "xxhash64",
          "variant": "optimized",
          "ns": {
            "dew": 93672,
            "c": 93512,
            "rust": 93988,
            "zig": 94162,
            "goose": 93020
          },
          "ratios": {
            "dew": 1.0017,
            "c": 1.0,
            "rust": 1.0051,
            "zig": 1.007,
            "goose": 0.9947
          }
        },
        {
          "name": "varint_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 1636132,
            "c": 1395306,
            "rust": 1416855,
            "zig": 1411545,
            "goose": 1562675
          },
          "ratios": {
            "dew": 1.1726,
            "c": 1.0,
            "rust": 1.0154,
            "zig": 1.0116,
            "goose": 1.12
          }
        },
        {
          "name": "varint_codec",
          "variant": "optimized",
          "ns": {
            "dew": 1524924,
            "c": 1207326,
            "rust": 1172868,
            "zig": 1234100,
            "goose": 1451406
          },
          "ratios": {
            "dew": 1.2631,
            "c": 1.0,
            "rust": 0.9715,
            "zig": 1.0222,
            "goose": 1.2022
          }
        },
        {
          "name": "utf8_count",
          "variant": "idiomatic",
          "ns": {
            "dew": 279339,
            "c": 289577,
            "rust": 260654,
            "zig": 316492,
            "goose": 290526
          },
          "ratios": {
            "dew": 0.9646,
            "c": 1.0,
            "rust": 0.9001,
            "zig": 1.0929,
            "goose": 1.0033
          }
        },
        {
          "name": "utf8_count",
          "variant": "optimized",
          "ns": {
            "dew": 191039,
            "c": 291720,
            "rust": 231208,
            "zig": 133515,
            "goose": 106657
          },
          "ratios": {
            "dew": 0.6549,
            "c": 1.0,
            "rust": 0.7926,
            "zig": 0.4577,
            "goose": 0.3656
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0032,
          "c": 1.0,
          "rust": 1.2588,
          "zig": 0.9211,
          "goose": 0.8826
        },
        "idiomatic": {
          "dew": 1.0027,
          "c": 1.0,
          "rust": 1.5508,
          "zig": 1.0252,
          "goose": 1.0004
        },
        "optimized": {
          "dew": 1.0037,
          "c": 1.0,
          "rust": 1.0218,
          "zig": 0.8276,
          "goose": 0.7787
        }
      },
      "buildMs": {
        "dew": 10.8,
        "c": 20.1,
        "rust": 1746.2,
        "zig": 482.7,
        "goose": 426.7
      },
      "binKiB": {
        "dew": 266.0,
        "c": 1430.1,
        "rust": 2212.8,
        "zig": 1159.2,
        "goose": 2128.7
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
            "dew": 486309,
            "c": 469455,
            "rust": 655052,
            "zig": 485642,
            "goose": 527522
          },
          "ratios": {
            "dew": 1.0359,
            "c": 1.0,
            "rust": 1.3953,
            "zig": 1.0345,
            "goose": 1.1237
          }
        },
        {
          "name": "knapsack_dp",
          "variant": "optimized",
          "ns": {
            "dew": 267553,
            "c": 381772,
            "rust": 644603,
            "zig": 157826,
            "goose": 275480
          },
          "ratios": {
            "dew": 0.7008,
            "c": 1.0,
            "rust": 1.6885,
            "zig": 0.4134,
            "goose": 0.7216
          }
        },
        {
          "name": "edit_distance",
          "variant": "idiomatic",
          "ns": {
            "dew": 356609,
            "c": 500449,
            "rust": 492192,
            "zig": 498816,
            "goose": 485887
          },
          "ratios": {
            "dew": 0.7126,
            "c": 1.0,
            "rust": 0.9835,
            "zig": 0.9967,
            "goose": 0.9709
          }
        },
        {
          "name": "edit_distance",
          "variant": "optimized",
          "ns": {
            "dew": 19461,
            "c": 17727,
            "rust": 17592,
            "zig": 18071,
            "goose": 18069
          },
          "ratios": {
            "dew": 1.0978,
            "c": 1.0,
            "rust": 0.9924,
            "zig": 1.0194,
            "goose": 1.0193
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "idiomatic",
          "ns": {
            "dew": 50812552,
            "c": 39383177,
            "rust": 37664479,
            "zig": 39269948,
            "goose": 39085313
          },
          "ratios": {
            "dew": 1.2902,
            "c": 1.0,
            "rust": 0.9564,
            "zig": 0.9971,
            "goose": 0.9924
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "optimized",
          "ns": {
            "dew": 2926458,
            "c": 2599927,
            "rust": 2592062,
            "zig": 2605448,
            "goose": 20
          },
          "ratios": {
            "dew": 1.1256,
            "c": 1.0,
            "rust": 0.997,
            "zig": 1.0021,
            "goose": 0.0
          }
        },
        {
          "name": "astar_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 2060382,
            "c": 1986362,
            "rust": 1974305,
            "zig": 2187100,
            "goose": 1933677
          },
          "ratios": {
            "dew": 1.0373,
            "c": 1.0,
            "rust": 0.9939,
            "zig": 1.1011,
            "goose": 0.9735
          }
        },
        {
          "name": "astar_grid",
          "variant": "optimized",
          "ns": {
            "dew": 820150,
            "c": 1203683,
            "rust": 1192432,
            "zig": 1210217,
            "goose": 1306687
          },
          "ratios": {
            "dew": 0.6814,
            "c": 1.0,
            "rust": 0.9907,
            "zig": 1.0054,
            "goose": 1.0856
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9348,
          "c": 1.0,
          "rust": 1.101,
          "zig": 0.9125,
          "goose": 0.2246
        },
        "idiomatic": {
          "dew": 0.997,
          "c": 1.0,
          "rust": 1.0687,
          "zig": 1.0315,
          "goose": 1.0132
        },
        "optimized": {
          "dew": 0.8764,
          "c": 1.0,
          "rust": 1.1342,
          "zig": 0.8072,
          "goose": 0.0498
        }
      },
      "buildMs": {
        "dew": 10.7,
        "c": 21.6,
        "rust": 1718.9,
        "zig": 565.3,
        "goose": 478.8
      },
      "binKiB": {
        "dew": 334.2,
        "c": 1445.1,
        "rust": 2208.0,
        "zig": 1205.2,
        "goose": 2159.7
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
            "dew": 3319414,
            "c": 3060052,
            "rust": 3118411,
            "zig": 3022135,
            "goose": 3132682
          },
          "ratios": {
            "dew": 1.0848,
            "c": 1.0,
            "rust": 1.0191,
            "zig": 0.9876,
            "goose": 1.0237
          }
        },
        {
          "name": "huffman_codec",
          "variant": "optimized",
          "ns": {
            "dew": 598113,
            "c": 644856,
            "rust": 639156,
            "zig": 646721,
            "goose": 656673
          },
          "ratios": {
            "dew": 0.9275,
            "c": 1.0,
            "rust": 0.9912,
            "zig": 1.0029,
            "goose": 1.0183
          }
        },
        {
          "name": "hex_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 3068645,
            "c": 2389140,
            "rust": 4386875,
            "zig": 4535599,
            "goose": 847521
          },
          "ratios": {
            "dew": 1.2844,
            "c": 1.0,
            "rust": 1.8362,
            "zig": 1.8984,
            "goose": 0.3547
          }
        },
        {
          "name": "hex_codec",
          "variant": "optimized",
          "ns": {
            "dew": 509739,
            "c": 651770,
            "rust": 720130,
            "zig": 733979,
            "goose": 597470
          },
          "ratios": {
            "dew": 0.7821,
            "c": 1.0,
            "rust": 1.1049,
            "zig": 1.1261,
            "goose": 0.9167
          }
        },
        {
          "name": "glob_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 118657135,
            "c": 119854115,
            "rust": 130855052,
            "zig": 126484010,
            "goose": 178035312
          },
          "ratios": {
            "dew": 0.99,
            "c": 1.0,
            "rust": 1.0918,
            "zig": 1.0553,
            "goose": 1.4854
          }
        },
        {
          "name": "glob_match",
          "variant": "optimized",
          "ns": {
            "dew": 568812,
            "c": 1771458,
            "rust": 1856309,
            "zig": 1775136,
            "goose": 2174123
          },
          "ratios": {
            "dew": 0.3211,
            "c": 1.0,
            "rust": 1.0479,
            "zig": 1.0021,
            "goose": 1.2273
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 3907239,
            "c": 4157100,
            "rust": 3692222,
            "zig": 4155573,
            "goose": 6688073
          },
          "ratios": {
            "dew": 0.9399,
            "c": 1.0,
            "rust": 0.8882,
            "zig": 0.9996,
            "goose": 1.6088
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "optimized",
          "ns": {
            "dew": 376360,
            "c": 383659,
            "rust": 407454,
            "zig": 390885,
            "goose": 389886
          },
          "ratios": {
            "dew": 0.981,
            "c": 1.0,
            "rust": 1.062,
            "zig": 1.0188,
            "goose": 1.0162
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8589,
          "c": 1.0,
          "rust": 1.1043,
          "zig": 1.1086,
          "goose": 1.0013
        },
        "idiomatic": {
          "dew": 1.0671,
          "c": 1.0,
          "rust": 1.1606,
          "zig": 1.1859,
          "goose": 0.9652
        },
        "optimized": {
          "dew": 0.6914,
          "c": 1.0,
          "rust": 1.0507,
          "zig": 1.0362,
          "goose": 1.0388
        }
      },
      "buildMs": {
        "dew": 13.6,
        "c": 19.9,
        "rust": 1869.4,
        "zig": 711.2,
        "goose": 986.8
      },
      "binKiB": {
        "dew": 266.0,
        "c": 1445.4,
        "rust": 2224.1,
        "zig": 1249.2,
        "goose": 2226.3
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
            "dew": 2734253,
            "c": 4066770,
            "rust": 2252265,
            "zig": 4118489,
            "goose": 2488989
          },
          "ratios": {
            "dew": 0.6723,
            "c": 1.0,
            "rust": 0.5538,
            "zig": 1.0127,
            "goose": 0.612
          }
        },
        {
          "name": "convex_hull",
          "variant": "optimized",
          "ns": {
            "dew": 291753,
            "c": 374364,
            "rust": 375940,
            "zig": 372816,
            "goose": 365504
          },
          "ratios": {
            "dew": 0.7793,
            "c": 1.0,
            "rust": 1.0042,
            "zig": 0.9959,
            "goose": 0.9763
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "idiomatic",
          "ns": {
            "dew": 936888,
            "c": 3022721,
            "rust": 3214492,
            "zig": 2920494,
            "goose": 3022890
          },
          "ratios": {
            "dew": 0.3099,
            "c": 1.0,
            "rust": 1.0634,
            "zig": 0.9662,
            "goose": 1.0001
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "optimized",
          "ns": {
            "dew": 57802,
            "c": 34498,
            "rust": 37014,
            "zig": 38458,
            "goose": 33729
          },
          "ratios": {
            "dew": 1.6755,
            "c": 1.0,
            "rust": 1.0729,
            "zig": 1.1148,
            "goose": 0.9777
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "idiomatic",
          "ns": {
            "dew": 54896406,
            "c": 39377188,
            "rust": 42089844,
            "zig": 38659948,
            "goose": 40795989
          },
          "ratios": {
            "dew": 1.3941,
            "c": 1.0,
            "rust": 1.0689,
            "zig": 0.9818,
            "goose": 1.036
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "optimized",
          "ns": {
            "dew": 1184010,
            "c": 2000963,
            "rust": 1979278,
            "zig": 1926571,
            "goose": 2114409
          },
          "ratios": {
            "dew": 0.5917,
            "c": 1.0,
            "rust": 0.9892,
            "zig": 0.9628,
            "goose": 1.0567
          }
        },
        {
          "name": "triangle_raster",
          "variant": "idiomatic",
          "ns": {
            "dew": 1414307,
            "c": 2885195,
            "rust": 2695039,
            "zig": 2836549,
            "goose": 2635494
          },
          "ratios": {
            "dew": 0.4902,
            "c": 1.0,
            "rust": 0.9341,
            "zig": 0.9831,
            "goose": 0.9135
          }
        },
        {
          "name": "triangle_raster",
          "variant": "optimized",
          "ns": {
            "dew": 1351088,
            "c": 3124622,
            "rust": 2683500,
            "zig": 1172022,
            "goose": 1919754
          },
          "ratios": {
            "dew": 0.4324,
            "c": 1.0,
            "rust": 0.8588,
            "zig": 0.3751,
            "goose": 0.6144
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6834,
          "c": 1.0,
          "rust": 0.9255,
          "zig": 0.8857,
          "goose": 0.8798
        },
        "idiomatic": {
          "dew": 0.6143,
          "c": 1.0,
          "rust": 0.8757,
          "zig": 0.9858,
          "goose": 0.8724
        },
        "optimized": {
          "dew": 0.7603,
          "c": 1.0,
          "rust": 0.9781,
          "zig": 0.7957,
          "goose": 0.8873
        }
      },
      "buildMs": {
        "dew": 46.0,
        "c": 20.7,
        "rust": 1982.3,
        "zig": 8612.5,
        "goose": 628.8
      },
      "binKiB": {
        "dew": 330.0,
        "c": 1443.5,
        "rust": 2217.6,
        "zig": 3964.5,
        "goose": 2201.6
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
            "dew": 2086406,
            "c": 2856796,
            "rust": 2863385,
            "zig": 2853255,
            "goose": 2855859
          },
          "ratios": {
            "dew": 0.7303,
            "c": 1.0,
            "rust": 1.0023,
            "zig": 0.9988,
            "goose": 0.9997
          }
        },
        {
          "name": "bigint_mul",
          "variant": "optimized",
          "ns": {
            "dew": 1160829,
            "c": 875692,
            "rust": 870125,
            "zig": 879892,
            "goose": 923984
          },
          "ratios": {
            "dew": 1.3256,
            "c": 1.0,
            "rust": 0.9936,
            "zig": 1.0048,
            "goose": 1.0551
          }
        },
        {
          "name": "game_of_life",
          "variant": "idiomatic",
          "ns": {
            "dew": 26044427,
            "c": 20930313,
            "rust": 37424219,
            "zig": 25679271,
            "goose": 14071719
          },
          "ratios": {
            "dew": 1.2443,
            "c": 1.0,
            "rust": 1.788,
            "zig": 1.2269,
            "goose": 0.6723
          }
        },
        {
          "name": "game_of_life",
          "variant": "optimized",
          "ns": {
            "dew": 502494,
            "c": 465910,
            "rust": 525480,
            "zig": 469257,
            "goose": 496788
          },
          "ratios": {
            "dew": 1.0785,
            "c": 1.0,
            "rust": 1.1279,
            "zig": 1.0072,
            "goose": 1.0663
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "idiomatic",
          "ns": {
            "dew": 6319792,
            "c": 5583333,
            "rust": 5963021,
            "zig": 5819115,
            "goose": 5973125
          },
          "ratios": {
            "dew": 1.1319,
            "c": 1.0,
            "rust": 1.068,
            "zig": 1.0422,
            "goose": 1.0698
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "optimized",
          "ns": {
            "dew": 386741,
            "c": 2099650,
            "rust": 5913072,
            "zig": 1876882,
            "goose": 2212474
          },
          "ratios": {
            "dew": 0.1842,
            "c": 1.0,
            "rust": 2.8162,
            "zig": 0.8939,
            "goose": 1.0537
          }
        },
        {
          "name": "bloom_filter",
          "variant": "idiomatic",
          "ns": {
            "dew": 2215295,
            "c": 1499843,
            "rust": 1441857,
            "zig": 1427523,
            "goose": 1430167
          },
          "ratios": {
            "dew": 1.477,
            "c": 1.0,
            "rust": 0.9613,
            "zig": 0.9518,
            "goose": 0.9535
          }
        },
        {
          "name": "bloom_filter",
          "variant": "optimized",
          "ns": {
            "dew": 1642552,
            "c": 910234,
            "rust": 889697,
            "zig": 897545,
            "goose": 829768
          },
          "ratios": {
            "dew": 1.8045,
            "c": 1.0,
            "rust": 0.9774,
            "zig": 0.9861,
            "goose": 0.9116
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9601,
          "c": 1.0,
          "rust": 1.2424,
          "zig": 1.0102,
          "goose": 0.9632
        },
        "idiomatic": {
          "dew": 1.1102,
          "c": 1.0,
          "rust": 1.1647,
          "zig": 1.05,
          "goose": 0.91
        },
        "optimized": {
          "dew": 0.8303,
          "c": 1.0,
          "rust": 1.3253,
          "zig": 0.9718,
          "goose": 1.0196
        }
      },
      "buildMs": {
        "dew": 12.5,
        "c": 21.5,
        "rust": 1841.0,
        "zig": 649.2,
        "goose": 391.1
      },
      "binKiB": {
        "dew": 266.0,
        "c": 1458.4,
        "rust": 2214.8,
        "zig": 1225.4,
        "goose": 2159.0
      }
    }
  ]
};

// Generated from build/benchmarks/results_riscv64.json (99 cases, 12 suites, VisionFive 2 SiFive U74 CPU 3).
export const BENCHMARKS_RISCV64: BenchmarkDataset = {
  "cpu": "VisionFive 2 \u00b7 SiFive U74 (RISC-V 64)",
  "resultsFile": "RESULTS_RISCV64.md",
  "totalCases": 99,
  "idiomaticCases": 51,
  "optimizedCases": 48,
  "summary": {
    "all": {
      "dew": 0.8288,
      "c": 1.0,
      "rust": 1.112,
      "zig": 1.0268,
      "goose": 1.3143
    },
    "idiomatic": {
      "dew": 1.1092,
      "c": 1.0,
      "rust": 1.102,
      "zig": 1.0735,
      "goose": 1.6989
    },
    "optimized": {
      "dew": 0.6081,
      "c": 1.0,
      "rust": 1.1227,
      "zig": 0.9795,
      "goose": 1.0006
    }
  },
  "buildSummary": {
    "medianCompileMs": {
      "dew": 434.0,
      "c": 28.8,
      "rust": 1684.2,
      "zig": 679.0,
      "goose": 526.9
    },
    "medianBinKiB": {
      "dew": 254.9,
      "c": 1676.3,
      "rust": 2771.4,
      "zig": 1490.4,
      "goose": 2489.1
    },
    "selfHost": [
      {
        "target": "x86_64 rel",
        "time": "440.9 ms",
        "rss": "26.1 MiB"
      },
      {
        "target": "x86_64 dbg",
        "time": "182.1 ms",
        "rss": "16.9 MiB"
      },
      {
        "target": "aarch64",
        "time": "221.8 ms",
        "rss": "22.3 MiB"
      },
      {
        "target": "riscv64",
        "time": "366.0 ms",
        "rss": "24.7 MiB"
      },
      {
        "target": "wasm32",
        "time": "225.7 ms",
        "rss": "19.9 MiB"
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
            "dew": 87788286,
            "c": 68809633,
            "rust": 61012920,
            "zig": 67554348,
            "goose": 76594094
          },
          "ratios": {
            "dew": 1.2758,
            "c": 1.0,
            "rust": 0.8867,
            "zig": 0.9818,
            "goose": 1.1131
          }
        },
        {
          "name": "nbody",
          "variant": "optimized",
          "ns": {
            "dew": 43114003,
            "c": 68794883,
            "rust": 61010170,
            "zig": 68148865,
            "goose": 61976945
          },
          "ratios": {
            "dew": 0.6267,
            "c": 1.0,
            "rust": 0.8868,
            "zig": 0.9906,
            "goose": 0.9009
          }
        },
        {
          "name": "mandelbrot",
          "variant": "idiomatic",
          "ns": {
            "dew": 98376717,
            "c": 98676201,
            "rust": 119447519,
            "zig": 119437268,
            "goose": 119438266
          },
          "ratios": {
            "dew": 0.997,
            "c": 1.0,
            "rust": 1.2105,
            "zig": 1.2104,
            "goose": 1.2104
          }
        },
        {
          "name": "mandelbrot",
          "variant": "optimized",
          "ns": {
            "dew": 7789386,
            "c": 9767267,
            "rust": 10961050,
            "zig": 7038067,
            "goose": 6384549
          },
          "ratios": {
            "dew": 0.7975,
            "c": 1.0,
            "rust": 1.1222,
            "zig": 0.7206,
            "goose": 0.6537
          }
        },
        {
          "name": "matmul",
          "variant": "idiomatic",
          "ns": {
            "dew": 32115560,
            "c": 29581810,
            "rust": 39906842,
            "zig": 40560610,
            "goose": 131942858
          },
          "ratios": {
            "dew": 1.0857,
            "c": 1.0,
            "rust": 1.349,
            "zig": 1.3711,
            "goose": 4.4603
          }
        },
        {
          "name": "matmul",
          "variant": "optimized",
          "ns": {
            "dew": 5852102,
            "c": 29571809,
            "rust": 39908592,
            "zig": 8934994,
            "goose": 32242632
          },
          "ratios": {
            "dew": 0.1979,
            "c": 1.0,
            "rust": 1.3495,
            "zig": 0.3021,
            "goose": 1.0903
          }
        },
        {
          "name": "spectral_norm",
          "variant": "idiomatic",
          "ns": {
            "dew": 266026113,
            "c": 273446235,
            "rust": 309758476,
            "zig": 303356298,
            "goose": 318656963
          },
          "ratios": {
            "dew": 0.9729,
            "c": 1.0,
            "rust": 1.1328,
            "zig": 1.1094,
            "goose": 1.1653
          }
        },
        {
          "name": "spectral_norm",
          "variant": "optimized",
          "ns": {
            "dew": 55820466,
            "c": 273459235,
            "rust": 309738224,
            "zig": 259255590,
            "goose": 297816142
          },
          "ratios": {
            "dew": 0.2041,
            "c": 1.0,
            "rust": 1.1327,
            "zig": 0.9481,
            "goose": 1.0891
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "idiomatic",
          "ns": {
            "dew": 12518716,
            "c": 12097081,
            "rust": 10917549,
            "zig": 11084553,
            "goose": 13783376
          },
          "ratios": {
            "dew": 1.0349,
            "c": 1.0,
            "rust": 0.9025,
            "zig": 0.9163,
            "goose": 1.1394
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "optimized",
          "ns": {
            "dew": 11298196,
            "c": 12096831,
            "rust": 10916798,
            "zig": 5119640,
            "goose": 7577457
          },
          "ratios": {
            "dew": 0.934,
            "c": 1.0,
            "rust": 0.9025,
            "zig": 0.4232,
            "goose": 0.6264
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6948,
          "c": 1.0,
          "rust": 1.0735,
          "zig": 0.8234,
          "goose": 1.1333
        },
        "idiomatic": {
          "dew": 1.0681,
          "c": 1.0,
          "rust": 1.0816,
          "zig": 1.1062,
          "goose": 1.5149
        },
        "optimized": {
          "dew": 0.452,
          "c": 1.0,
          "rust": 1.0654,
          "zig": 0.613,
          "goose": 0.8478
        }
      },
      "buildMs": {
        "dew": 427.0,
        "c": 28.6,
        "rust": 1624.5,
        "zig": 705.0,
        "goose": 1030.0
      },
      "binKiB": {
        "dew": 257.1,
        "c": 1672.3,
        "rust": 2767.6,
        "zig": 1493.4,
        "goose": 2487.2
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
            "dew": 19574838,
            "c": 20205802,
            "rust": 20094798,
            "zig": 17561730,
            "goose": 16190192
          },
          "ratios": {
            "dew": 0.9688,
            "c": 1.0,
            "rust": 0.9945,
            "zig": 0.8691,
            "goose": 0.8013
          }
        },
        {
          "name": "sieve",
          "variant": "optimized",
          "ns": {
            "dew": 2388624,
            "c": 4805297,
            "rust": 19982796,
            "zig": 3323090,
            "goose": 4026193
          },
          "ratios": {
            "dew": 0.4971,
            "c": 1.0,
            "rust": 4.1585,
            "zig": 0.6915,
            "goose": 0.8379
          }
        },
        {
          "name": "sha256",
          "variant": "idiomatic",
          "ns": {
            "dew": 6009478,
            "c": 7902465,
            "rust": 7659459,
            "zig": 7569957,
            "goose": 7564206
          },
          "ratios": {
            "dew": 0.7605,
            "c": 1.0,
            "rust": 0.9692,
            "zig": 0.9579,
            "goose": 0.9572
          }
        },
        {
          "name": "sha256",
          "variant": "optimized",
          "ns": {
            "dew": 6103605,
            "c": 7344575,
            "rust": 6801685,
            "zig": 7560207,
            "goose": 7679460
          },
          "ratios": {
            "dew": 0.831,
            "c": 1.0,
            "rust": 0.9261,
            "zig": 1.0294,
            "goose": 1.0456
          }
        },
        {
          "name": "chacha20",
          "variant": "idiomatic",
          "ns": {
            "dew": 9305911,
            "c": 11317059,
            "rust": 10803295,
            "zig": 11329060,
            "goose": 11326809
          },
          "ratios": {
            "dew": 0.8223,
            "c": 1.0,
            "rust": 0.9546,
            "zig": 1.0011,
            "goose": 1.0009
          }
        },
        {
          "name": "chacha20",
          "variant": "optimized",
          "ns": {
            "dew": 7315126,
            "c": 11316059,
            "rust": 10804045,
            "zig": 33222658,
            "goose": 23888652
          },
          "ratios": {
            "dew": 0.6464,
            "c": 1.0,
            "rust": 0.9548,
            "zig": 2.9359,
            "goose": 2.111
          }
        },
        {
          "name": "fft",
          "variant": "idiomatic",
          "ns": {
            "dew": 2867949,
            "c": 2548969,
            "rust": 2152767,
            "zig": 3004332,
            "goose": 9301504
          },
          "ratios": {
            "dew": 1.1251,
            "c": 1.0,
            "rust": 0.8446,
            "zig": 1.1786,
            "goose": 3.6491
          }
        },
        {
          "name": "fft",
          "variant": "optimized",
          "ns": {
            "dew": 2299489,
            "c": 3348029,
            "rust": 2151975,
            "zig": 1687546,
            "goose": 8830991
          },
          "ratios": {
            "dew": 0.6868,
            "c": 1.0,
            "rust": 0.6428,
            "zig": 0.504,
            "goose": 2.6377
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7711,
          "c": 1.0,
          "rust": 1.079,
          "zig": 1.0043,
          "goose": 1.3866
        },
        "idiomatic": {
          "dew": 0.9086,
          "c": 1.0,
          "rust": 0.9389,
          "zig": 0.9956,
          "goose": 1.2937
        },
        "optimized": {
          "dew": 0.6544,
          "c": 1.0,
          "rust": 1.2399,
          "zig": 1.0131,
          "goose": 1.4862
        }
      },
      "buildMs": {
        "dew": 431.9,
        "c": 28.9,
        "rust": 1582.8,
        "zig": 750.9,
        "goose": 527.5
      },
      "binKiB": {
        "dew": 222.4,
        "c": 1721.4,
        "rust": 2762.1,
        "zig": 1516.5,
        "goose": 2498.5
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
            "dew": 1008195,
            "c": 983044,
            "rust": 1159323,
            "zig": 670280,
            "goose": 1109453
          },
          "ratios": {
            "dew": 1.0256,
            "c": 1.0,
            "rust": 1.1793,
            "zig": 0.6818,
            "goose": 1.1286
          }
        },
        {
          "name": "json_parse",
          "variant": "optimized",
          "ns": {
            "dew": 742091,
            "c": 983205,
            "rust": 1166948,
            "zig": 2644222,
            "goose": 623201
          },
          "ratios": {
            "dew": 0.7548,
            "c": 1.0,
            "rust": 1.1869,
            "zig": 2.6894,
            "goose": 0.6338
          }
        },
        {
          "name": "csv_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 4184405,
            "c": 5934412,
            "rust": 5876660,
            "zig": 5095889,
            "goose": 5475524
          },
          "ratios": {
            "dew": 0.7051,
            "c": 1.0,
            "rust": 0.9903,
            "zig": 0.8587,
            "goose": 0.9227
          }
        },
        {
          "name": "csv_parse",
          "variant": "optimized",
          "ns": {
            "dew": 4293824,
            "c": 5935287,
            "rust": 5452024,
            "zig": 10067275,
            "goose": 4092778
          },
          "ratios": {
            "dew": 0.7234,
            "c": 1.0,
            "rust": 0.9186,
            "zig": 1.6962,
            "goose": 0.6896
          }
        },
        {
          "name": "base64",
          "variant": "idiomatic",
          "ns": {
            "dew": 2459592,
            "c": 2052606,
            "rust": 2576132,
            "zig": 2051606,
            "goose": 2577570
          },
          "ratios": {
            "dew": 1.1983,
            "c": 1.0,
            "rust": 1.2551,
            "zig": 0.9995,
            "goose": 1.2558
          }
        },
        {
          "name": "base64",
          "variant": "optimized",
          "ns": {
            "dew": 1484497,
            "c": 2115641,
            "rust": 1999376,
            "zig": 2125849,
            "goose": 2411649
          },
          "ratios": {
            "dew": 0.7017,
            "c": 1.0,
            "rust": 0.945,
            "zig": 1.0048,
            "goose": 1.1399
          }
        },
        {
          "name": "lz_compress",
          "variant": "idiomatic",
          "ns": {
            "dew": 2129745,
            "c": 1640652,
            "rust": 2429066,
            "zig": 1761869,
            "goose": 2501018
          },
          "ratios": {
            "dew": 1.2981,
            "c": 1.0,
            "rust": 1.4805,
            "zig": 1.0739,
            "goose": 1.5244
          }
        },
        {
          "name": "lz_compress",
          "variant": "optimized",
          "ns": {
            "dew": 1946533,
            "c": 1665951,
            "rust": 1779392,
            "zig": 1640544,
            "goose": 1727890
          },
          "ratios": {
            "dew": 1.1684,
            "c": 1.0,
            "rust": 1.0681,
            "zig": 0.9847,
            "goose": 1.0372
          }
        },
        {
          "name": "expr_eval",
          "variant": "idiomatic",
          "ns": {
            "dew": 5020086,
            "c": 3570660,
            "rust": 3719039,
            "zig": 3512033,
            "goose": 9041997
          },
          "ratios": {
            "dew": 1.4059,
            "c": 1.0,
            "rust": 1.0416,
            "zig": 0.9836,
            "goose": 2.5323
          }
        },
        {
          "name": "expr_eval",
          "variant": "optimized",
          "ns": {
            "dew": 3163929,
            "c": 2571720,
            "rust": 2545219,
            "zig": 2802126,
            "goose": 2513168
          },
          "ratios": {
            "dew": 1.2303,
            "c": 1.0,
            "rust": 0.9897,
            "zig": 1.0896,
            "goose": 0.9772
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9863,
          "c": 1.0,
          "rust": 1.0943,
          "zig": 1.1176,
          "goose": 1.0981
        },
        "idiomatic": {
          "dew": 1.096,
          "c": 1.0,
          "rust": 1.1771,
          "zig": 0.9083,
          "goose": 1.3824
        },
        "optimized": {
          "dew": 0.8875,
          "c": 1.0,
          "rust": 1.0172,
          "zig": 1.3752,
          "goose": 0.8723
        }
      },
      "buildMs": {
        "dew": 436.1,
        "c": 29.6,
        "rust": 1848.5,
        "zig": 1626.1,
        "goose": 433.7
      },
      "binKiB": {
        "dew": 252.6,
        "c": 1692.1,
        "rust": 2785.5,
        "zig": 1881.8,
        "goose": 2475.7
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
            "dew": 11163692,
            "c": 11840323,
            "rust": 11466063,
            "zig": 32880398,
            "goose": 58143588
          },
          "ratios": {
            "dew": 0.9429,
            "c": 1.0,
            "rust": 0.9684,
            "zig": 2.777,
            "goose": 4.9106
          }
        },
        {
          "name": "sort_u64",
          "variant": "optimized",
          "ns": {
            "dew": 6947369,
            "c": 7450454,
            "rust": 6878688,
            "zig": 7602707,
            "goose": 14368392
          },
          "ratios": {
            "dew": 0.9325,
            "c": 1.0,
            "rust": 0.9233,
            "zig": 1.0204,
            "goose": 1.9285
          }
        },
        {
          "name": "sort_u32",
          "variant": "idiomatic",
          "ns": {
            "dew": 9818919,
            "c": 10078275,
            "rust": 10150777,
            "zig": 20333555,
            "goose": 29285299
          },
          "ratios": {
            "dew": 0.9743,
            "c": 1.0,
            "rust": 1.0072,
            "zig": 2.0176,
            "goose": 2.9058
          }
        },
        {
          "name": "sort_u32",
          "variant": "optimized",
          "ns": {
            "dew": 6672115,
            "c": 8079470,
            "rust": 7801463,
            "zig": 8126722,
            "goose": 10834796
          },
          "ratios": {
            "dew": 0.8258,
            "c": 1.0,
            "rust": 0.9656,
            "zig": 1.0058,
            "goose": 1.341
          }
        },
        {
          "name": "binary_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 22982394,
            "c": 24175910,
            "rust": 22977878,
            "zig": 22550116,
            "goose": 40528607
          },
          "ratios": {
            "dew": 0.9506,
            "c": 1.0,
            "rust": 0.9504,
            "zig": 0.9328,
            "goose": 1.6764
          }
        },
        {
          "name": "binary_search",
          "variant": "optimized",
          "ns": {
            "dew": 8681149,
            "c": 22344110,
            "rust": 22048352,
            "zig": 22695870,
            "goose": 41578885
          },
          "ratios": {
            "dew": 0.3885,
            "c": 1.0,
            "rust": 0.9868,
            "zig": 1.0157,
            "goose": 1.8608
          }
        },
        {
          "name": "string_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 33303322,
            "c": 31157350,
            "rust": 37311019,
            "zig": 29842065,
            "goose": 29987069
          },
          "ratios": {
            "dew": 1.0689,
            "c": 1.0,
            "rust": 1.1975,
            "zig": 0.9578,
            "goose": 0.9624
          }
        },
        {
          "name": "string_search",
          "variant": "optimized",
          "ns": {
            "dew": 5537095,
            "c": 30891594,
            "rust": 37389021,
            "zig": 52549685,
            "goose": 52277927
          },
          "ratios": {
            "dew": 0.1792,
            "c": 1.0,
            "rust": 1.2103,
            "zig": 1.7011,
            "goose": 1.6923
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6877,
          "c": 1.0,
          "rust": 1.0211,
          "zig": 1.3138,
          "goose": 1.9236
        },
        "idiomatic": {
          "dew": 0.9829,
          "c": 1.0,
          "rust": 1.0265,
          "zig": 1.4957,
          "goose": 2.1905
        },
        "optimized": {
          "dew": 0.4812,
          "c": 1.0,
          "rust": 1.0158,
          "zig": 1.154,
          "goose": 1.6893
        }
      },
      "buildMs": {
        "dew": 464.7,
        "c": 28.7,
        "rust": 1697.4,
        "zig": 845.8,
        "goose": 515.2
      },
      "binKiB": {
        "dew": 476.1,
        "c": 1669.3,
        "rust": 2779.8,
        "zig": 1512.0,
        "goose": 2510.4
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
            "dew": 6967620,
            "c": 4492623,
            "rust": 5453273,
            "zig": 4395203,
            "goose": 17108717
          },
          "ratios": {
            "dew": 1.5509,
            "c": 1.0,
            "rust": 1.2138,
            "zig": 0.9783,
            "goose": 3.8082
          }
        },
        {
          "name": "dijkstra",
          "variant": "optimized",
          "ns": {
            "dew": 2295839,
            "c": 3642266,
            "rust": 3569264,
            "zig": 3574097,
            "goose": 9431757
          },
          "ratios": {
            "dew": 0.6303,
            "c": 1.0,
            "rust": 0.98,
            "zig": 0.9813,
            "goose": 2.5895
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "idiomatic",
          "ns": {
            "dew": 9503663,
            "c": 8108721,
            "rust": 8925744,
            "zig": 21340083,
            "goose": 37260267
          },
          "ratios": {
            "dew": 1.172,
            "c": 1.0,
            "rust": 1.1008,
            "zig": 2.6317,
            "goose": 4.5951
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "optimized",
          "ns": {
            "dew": 4283823,
            "c": 4618001,
            "rust": 4747379,
            "zig": 4849507,
            "goose": 9139749
          },
          "ratios": {
            "dew": 0.9276,
            "c": 1.0,
            "rust": 1.028,
            "zig": 1.0501,
            "goose": 1.9792
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "idiomatic",
          "ns": {
            "dew": 5108087,
            "c": 4124612,
            "rust": 4577500,
            "zig": 3285756,
            "goose": 5198517
          },
          "ratios": {
            "dew": 1.2384,
            "c": 1.0,
            "rust": 1.1098,
            "zig": 0.7966,
            "goose": 1.2604
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "optimized",
          "ns": {
            "dew": 2073993,
            "c": 2154683,
            "rust": 2060264,
            "zig": 1974262,
            "goose": 3735268
          },
          "ratios": {
            "dew": 0.9626,
            "c": 1.0,
            "rust": 0.9562,
            "zig": 0.9163,
            "goose": 1.7336
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0402,
          "c": 1.0,
          "rust": 1.0612,
          "zig": 1.1164,
          "goose": 2.41
        },
        "idiomatic": {
          "dew": 1.3106,
          "c": 1.0,
          "rust": 1.1403,
          "zig": 1.2705,
          "goose": 2.8044
        },
        "optimized": {
          "dew": 0.8256,
          "c": 1.0,
          "rust": 0.9876,
          "zig": 0.981,
          "goose": 2.0712
        }
      },
      "buildMs": {
        "dew": 459.3,
        "c": 28.7,
        "rust": 1601.0,
        "zig": 652.9,
        "goose": 548.0
      },
      "binKiB": {
        "dew": 285.6,
        "c": 1673.5,
        "rust": 2765.6,
        "zig": 1487.4,
        "goose": 2482.5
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
            "dew": 33064566,
            "c": 37249766,
            "rust": 28295022,
            "zig": 31550861,
            "goose": 43540688
          },
          "ratios": {
            "dew": 0.8876,
            "c": 1.0,
            "rust": 0.7596,
            "zig": 0.847,
            "goose": 1.1689
          }
        },
        {
          "name": "hashmap_u64",
          "variant": "optimized",
          "ns": {
            "dew": 13666984,
            "c": 22514865,
            "rust": 22890124,
            "zig": 23139632,
            "goose": 30184074
          },
          "ratios": {
            "dew": 0.607,
            "c": 1.0,
            "rust": 1.0167,
            "zig": 1.0277,
            "goose": 1.3406
          }
        },
        {
          "name": "hashmap_str",
          "variant": "idiomatic",
          "ns": {
            "dew": 7894635,
            "c": 6599930,
            "rust": 23631645,
            "zig": 7083944,
            "goose": 8858742
          },
          "ratios": {
            "dew": 1.1962,
            "c": 1.0,
            "rust": 3.5806,
            "zig": 1.0733,
            "goose": 1.3422
          }
        },
        {
          "name": "hashmap_str",
          "variant": "optimized",
          "ns": {
            "dew": 1510414,
            "c": 2312563,
            "rust": 2108724,
            "zig": 2274145,
            "goose": 4641376
          },
          "ratios": {
            "dew": 0.6531,
            "c": 1.0,
            "rust": 0.9119,
            "zig": 0.9834,
            "goose": 2.007
          }
        },
        {
          "name": "btree_ordered",
          "variant": "stdlib",
          "ns": {
            "dew": 29476754,
            "c": 21416584,
            "rust": 25308441,
            "zig": 20128799,
            "goose": 47756553
          },
          "ratios": {
            "dew": 1.3764,
            "c": 1.0,
            "rust": 1.1817,
            "zig": 0.9399,
            "goose": 2.2299
          }
        },
        {
          "name": "bitset_ops",
          "variant": "idiomatic",
          "ns": {
            "dew": 17256545,
            "c": 21210579,
            "rust": 24019156,
            "zig": 21161827,
            "goose": 35816727
          },
          "ratios": {
            "dew": 0.8136,
            "c": 1.0,
            "rust": 1.1324,
            "zig": 0.9977,
            "goose": 1.6886
          }
        },
        {
          "name": "bitset_ops",
          "variant": "optimized",
          "ns": {
            "dew": 96538,
            "c": 2251436,
            "rust": 23926903,
            "zig": 1931767,
            "goose": 7659709
          },
          "ratios": {
            "dew": 0.0429,
            "c": 1.0,
            "rust": 10.6274,
            "zig": 0.858,
            "goose": 3.4021
          }
        },
        {
          "name": "lru_cache",
          "variant": "stdlib",
          "ns": {
            "dew": 10426178,
            "c": 7539456,
            "rust": 12692846,
            "zig": 16953462,
            "goose": 16077439
          },
          "ratios": {
            "dew": 1.3829,
            "c": 1.0,
            "rust": 1.6835,
            "zig": 2.2486,
            "goose": 2.1324
          }
        },
        {
          "name": "fenwick_tree",
          "variant": "stdlib",
          "ns": {
            "dew": 35482856,
            "c": 27624753,
            "rust": 28039015,
            "zig": 27008487,
            "goose": 58369843
          },
          "ratios": {
            "dew": 1.2845,
            "c": 1.0,
            "rust": 1.015,
            "zig": 0.9777,
            "goose": 2.113
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.691,
          "c": 1.0,
          "rust": 1.5797,
          "zig": 1.0554,
          "goose": 1.8416
        },
        "idiomatic": {
          "dew": 1.1327,
          "c": 1.0,
          "rust": 1.3561,
          "zig": 1.1104,
          "goose": 1.728
        },
        "optimized": {
          "dew": 0.2571,
          "c": 1.0,
          "rust": 2.1438,
          "zig": 0.9536,
          "goose": 2.0919
        }
      },
      "buildMs": {
        "dew": 429.2,
        "c": 29.2,
        "rust": 1899.7,
        "zig": 914.9,
        "goose": 614.4
      },
      "binKiB": {
        "dew": 355.4,
        "c": 1696.1,
        "rust": 2802.9,
        "zig": 1573.2,
        "goose": 2508.7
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
            "dew": 8359643,
            "c": 8524732,
            "rust": 11573066,
            "zig": 10802795,
            "goose": 31566111
          },
          "ratios": {
            "dew": 0.9806,
            "c": 1.0,
            "rust": 1.3576,
            "zig": 1.2672,
            "goose": 3.7029
          }
        },
        {
          "name": "lu_solve",
          "variant": "optimized",
          "ns": {
            "dew": 5638346,
            "c": 7520705,
            "rust": 11570816,
            "zig": 3734601,
            "goose": 24959681
          },
          "ratios": {
            "dew": 0.7497,
            "c": 1.0,
            "rust": 1.5385,
            "zig": 0.4966,
            "goose": 3.3188
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "idiomatic",
          "ns": {
            "dew": 10681682,
            "c": 9806767,
            "rust": 9327754,
            "zig": 13278862,
            "goose": 34451940
          },
          "ratios": {
            "dew": 1.0892,
            "c": 1.0,
            "rust": 0.9512,
            "zig": 1.3541,
            "goose": 3.5131
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "optimized",
          "ns": {
            "dew": 7066121,
            "c": 7473454,
            "rust": 9323004,
            "zig": 5783282,
            "goose": 18042242
          },
          "ratios": {
            "dew": 0.9455,
            "c": 1.0,
            "rust": 1.2475,
            "zig": 0.7738,
            "goose": 2.4142
          }
        },
        {
          "name": "prefix_hist",
          "variant": "idiomatic",
          "ns": {
            "dew": 4219947,
            "c": 10067275,
            "rust": 5539776,
            "zig": 6563304,
            "goose": 6433675
          },
          "ratios": {
            "dew": 0.4192,
            "c": 1.0,
            "rust": 0.5503,
            "zig": 0.6519,
            "goose": 0.6391
          }
        },
        {
          "name": "prefix_hist",
          "variant": "optimized",
          "ns": {
            "dew": 2285489,
            "c": 2057306,
            "rust": 5550651,
            "zig": 2178434,
            "goose": 4919384
          },
          "ratios": {
            "dew": 1.1109,
            "c": 1.0,
            "rust": 2.698,
            "zig": 1.0589,
            "goose": 2.3912
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "idiomatic",
          "ns": {
            "dew": 21351864,
            "c": 52053419,
            "rust": 49377597,
            "zig": 52039920,
            "goose": 52046919
          },
          "ratios": {
            "dew": 0.4102,
            "c": 1.0,
            "rust": 0.9486,
            "zig": 0.9997,
            "goose": 0.9999
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "optimized",
          "ns": {
            "dew": 17349546,
            "c": 52051169,
            "rust": 49373596,
            "zig": 31861619,
            "goose": 750
          },
          "ratios": {
            "dew": 0.3333,
            "c": 1.0,
            "rust": 0.9486,
            "zig": 0.6121,
            "goose": 0.0
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6845,
          "c": 1.0,
          "rust": 1.1614,
          "zig": 0.8523,
          "goose": 0.4678
        },
        "idiomatic": {
          "dew": 0.6546,
          "c": 1.0,
          "rust": 0.9061,
          "zig": 1.0284,
          "goose": 1.698
        },
        "optimized": {
          "dew": 0.7158,
          "c": 1.0,
          "rust": 1.4887,
          "zig": 0.7064,
          "goose": 0.1289
        }
      },
      "buildMs": {
        "dew": 428.2,
        "c": 28.9,
        "rust": 1577.0,
        "zig": 517.3,
        "goose": 512.5
      },
      "binKiB": {
        "dew": 214.4,
        "c": 1665.2,
        "rust": 2757.3,
        "zig": 1386.0,
        "goose": 2469.0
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
            "dew": 6480235,
            "c": 6477802,
            "rust": 6479676,
            "zig": 6476551,
            "goose": 11384811
          },
          "ratios": {
            "dew": 1.0004,
            "c": 1.0,
            "rust": 1.0003,
            "zig": 0.9998,
            "goose": 1.7575
          }
        },
        {
          "name": "crc32",
          "variant": "optimized",
          "ns": {
            "dew": 2690245,
            "c": 2977018,
            "rust": 2627071,
            "zig": 2976081,
            "goose": 7442703
          },
          "ratios": {
            "dew": 0.9037,
            "c": 1.0,
            "rust": 0.8825,
            "zig": 0.9997,
            "goose": 2.5001
          }
        },
        {
          "name": "xxhash64",
          "variant": "idiomatic",
          "ns": {
            "dew": 3130490,
            "c": 2037091,
            "rust": 3546159,
            "zig": 1948767,
            "goose": 2037055
          },
          "ratios": {
            "dew": 1.5367,
            "c": 1.0,
            "rust": 1.7408,
            "zig": 0.9566,
            "goose": 1.0
          }
        },
        {
          "name": "xxhash64",
          "variant": "optimized",
          "ns": {
            "dew": 592735,
            "c": 2102985,
            "rust": 1752516,
            "zig": 2123891,
            "goose": 2321271
          },
          "ratios": {
            "dew": 0.2819,
            "c": 1.0,
            "rust": 0.8333,
            "zig": 1.0099,
            "goose": 1.1038
          }
        },
        {
          "name": "varint_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 5754472,
            "c": 4399370,
            "rust": 6041789,
            "zig": 4661627,
            "goose": 8292476
          },
          "ratios": {
            "dew": 1.308,
            "c": 1.0,
            "rust": 1.3733,
            "zig": 1.0596,
            "goose": 1.8849
          }
        },
        {
          "name": "varint_codec",
          "variant": "optimized",
          "ns": {
            "dew": 8715649,
            "c": 6946689,
            "rust": 7088193,
            "zig": 6917438,
            "goose": 7983718
          },
          "ratios": {
            "dew": 1.2546,
            "c": 1.0,
            "rust": 1.0204,
            "zig": 0.9958,
            "goose": 1.1493
          }
        },
        {
          "name": "utf8_count",
          "variant": "idiomatic",
          "ns": {
            "dew": 2458166,
            "c": 1668201,
            "rust": 1661076,
            "zig": 1667670,
            "goose": 1672920
          },
          "ratios": {
            "dew": 1.4735,
            "c": 1.0,
            "rust": 0.9957,
            "zig": 0.9997,
            "goose": 1.0028
          }
        },
        {
          "name": "utf8_count",
          "variant": "optimized",
          "ns": {
            "dew": 1445599,
            "c": 1656156,
            "rust": 1661420,
            "zig": 4143696,
            "goose": 1014956
          },
          "ratios": {
            "dew": 0.8729,
            "c": 1.0,
            "rust": 1.0032,
            "zig": 2.502,
            "goose": 0.6128
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9765,
          "c": 1.0,
          "rust": 1.0757,
          "zig": 1.1241,
          "goose": 1.2626
        },
        "idiomatic": {
          "dew": 1.312,
          "c": 1.0,
          "rust": 1.2422,
          "zig": 1.0033,
          "goose": 1.3501
        },
        "optimized": {
          "dew": 0.7267,
          "c": 1.0,
          "rust": 0.9315,
          "zig": 1.2594,
          "goose": 1.1807
        }
      },
      "buildMs": {
        "dew": 440.9,
        "c": 28.7,
        "rust": 1670.9,
        "zig": 520.5,
        "goose": 489.9
      },
      "binKiB": {
        "dew": 213.1,
        "c": 1672.3,
        "rust": 2775.3,
        "zig": 1372.0,
        "goose": 2471.9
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
            "dew": 3194804,
            "c": 3687933,
            "rust": 4764296,
            "zig": 3077084,
            "goose": 8749988
          },
          "ratios": {
            "dew": 0.8663,
            "c": 1.0,
            "rust": 1.2919,
            "zig": 0.8344,
            "goose": 2.3726
          }
        },
        {
          "name": "knapsack_dp",
          "variant": "optimized",
          "ns": {
            "dew": 1865948,
            "c": 2948130,
            "rust": 4762380,
            "zig": 1387871,
            "goose": 6421550
          },
          "ratios": {
            "dew": 0.6329,
            "c": 1.0,
            "rust": 1.6154,
            "zig": 0.4708,
            "goose": 2.1782
          }
        },
        {
          "name": "edit_distance",
          "variant": "idiomatic",
          "ns": {
            "dew": 3217929,
            "c": 3834271,
            "rust": 2769875,
            "zig": 3774519,
            "goose": 3758102
          },
          "ratios": {
            "dew": 0.8393,
            "c": 1.0,
            "rust": 0.7224,
            "zig": 0.9844,
            "goose": 0.9801
          }
        },
        {
          "name": "edit_distance",
          "variant": "optimized",
          "ns": {
            "dew": 75222,
            "c": 98427,
            "rust": 90007,
            "zig": 98050,
            "goose": 97545
          },
          "ratios": {
            "dew": 0.7642,
            "c": 1.0,
            "rust": 0.9145,
            "zig": 0.9962,
            "goose": 0.991
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "idiomatic",
          "ns": {
            "dew": 179453544,
            "c": 95272597,
            "rust": 98554187,
            "zig": 78453639,
            "goose": 86436107
          },
          "ratios": {
            "dew": 1.8836,
            "c": 1.0,
            "rust": 1.0344,
            "zig": 0.8235,
            "goose": 0.9073
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "optimized",
          "ns": {
            "dew": 8523644,
            "c": 9976772,
            "rust": 9322504,
            "zig": 10202528,
            "goose": 750
          },
          "ratios": {
            "dew": 0.8543,
            "c": 1.0,
            "rust": 0.9344,
            "zig": 1.0226,
            "goose": 0.0001
          }
        },
        {
          "name": "astar_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 8946401,
            "c": 7659708,
            "rust": 5936287,
            "zig": 7270698,
            "goose": 22692369
          },
          "ratios": {
            "dew": 1.168,
            "c": 1.0,
            "rust": 0.775,
            "zig": 0.9492,
            "goose": 2.9626
          }
        },
        {
          "name": "astar_grid",
          "variant": "optimized",
          "ns": {
            "dew": 3094052,
            "c": 5550776,
            "rust": 5334270,
            "zig": 5603152,
            "goose": 14944658
          },
          "ratios": {
            "dew": 0.5574,
            "c": 1.0,
            "rust": 0.961,
            "zig": 1.0094,
            "goose": 2.6924
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8827,
          "c": 1.0,
          "rust": 0.9991,
          "zig": 0.8641,
          "goose": 0.4781
        },
        "idiomatic": {
          "dew": 1.1246,
          "c": 1.0,
          "rust": 0.93,
          "zig": 0.8951,
          "goose": 1.5812
        },
        "optimized": {
          "dew": 0.6928,
          "c": 1.0,
          "rust": 1.0732,
          "zig": 0.8341,
          "goose": 0.1446
        }
      },
      "buildMs": {
        "dew": 428.5,
        "c": 28.5,
        "rust": 1658.0,
        "zig": 598.8,
        "goose": 526.2
      },
      "binKiB": {
        "dew": 349.8,
        "c": 1680.4,
        "rust": 2763.4,
        "zig": 1404.0,
        "goose": 2491.0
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
            "dew": 13642981,
            "c": 11011800,
            "rust": 10258529,
            "zig": 10137526,
            "goose": 16315694
          },
          "ratios": {
            "dew": 1.2389,
            "c": 1.0,
            "rust": 0.9316,
            "zig": 0.9206,
            "goose": 1.4817
          }
        },
        {
          "name": "huffman_codec",
          "variant": "optimized",
          "ns": {
            "dew": 1809186,
            "c": 2311813,
            "rust": 2307979,
            "zig": 2304854,
            "goose": 4572957
          },
          "ratios": {
            "dew": 0.7826,
            "c": 1.0,
            "rust": 0.9983,
            "zig": 0.997,
            "goose": 1.9781
          }
        },
        {
          "name": "hex_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 22227376,
            "c": 20723815,
            "rust": 22387110,
            "zig": 19603534,
            "goose": 13331613
          },
          "ratios": {
            "dew": 1.0726,
            "c": 1.0,
            "rust": 1.0803,
            "zig": 0.9459,
            "goose": 0.6433
          }
        },
        {
          "name": "hex_codec",
          "variant": "optimized",
          "ns": {
            "dew": 3654978,
            "c": 9349255,
            "rust": 9129249,
            "zig": 9432257,
            "goose": 15240665
          },
          "ratios": {
            "dew": 0.3909,
            "c": 1.0,
            "rust": 0.9765,
            "zig": 1.0089,
            "goose": 1.6301
          }
        },
        {
          "name": "glob_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 1246164836,
            "c": 577629483,
            "rust": 919802548,
            "zig": 806017693,
            "goose": 1240186253
          },
          "ratios": {
            "dew": 2.1574,
            "c": 1.0,
            "rust": 1.5924,
            "zig": 1.3954,
            "goose": 2.147
          }
        },
        {
          "name": "glob_match",
          "variant": "optimized",
          "ns": {
            "dew": 3270116,
            "c": 14494895,
            "rust": 10694291,
            "zig": 11881823,
            "goose": 14287389
          },
          "ratios": {
            "dew": 0.2256,
            "c": 1.0,
            "rust": 0.7378,
            "zig": 0.8197,
            "goose": 0.9857
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 31850776,
            "c": 22472862,
            "rust": 24360163,
            "zig": 23553141,
            "goose": 45610741
          },
          "ratios": {
            "dew": 1.4173,
            "c": 1.0,
            "rust": 1.084,
            "zig": 1.0481,
            "goose": 2.0296
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "optimized",
          "ns": {
            "dew": 3193136,
            "c": 3677350,
            "rust": 3581722,
            "zig": 3416468,
            "goose": 4569624
          },
          "ratios": {
            "dew": 0.8683,
            "c": 1.0,
            "rust": 0.974,
            "zig": 0.9291,
            "goose": 1.2426
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8381,
          "c": 1.0,
          "rust": 1.0248,
          "zig": 0.9969,
          "goose": 1.4186
        },
        "idiomatic": {
          "dew": 1.4198,
          "c": 1.0,
          "rust": 1.148,
          "zig": 1.0623,
          "goose": 1.4276
        },
        "optimized": {
          "dew": 0.4948,
          "c": 1.0,
          "rust": 0.9149,
          "zig": 0.9355,
          "goose": 1.4097
        }
      },
      "buildMs": {
        "dew": 427.0,
        "c": 29.7,
        "rust": 1775.8,
        "zig": 623.4,
        "goose": 874.8
      },
      "binKiB": {
        "dew": 252.3,
        "c": 1675.4,
        "rust": 2791.3,
        "zig": 1437.2,
        "goose": 2589.8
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
            "dew": 12452956,
            "c": 11013550,
            "rust": 11306807,
            "zig": 24725923,
            "goose": 48771328
          },
          "ratios": {
            "dew": 1.1307,
            "c": 1.0,
            "rust": 1.0266,
            "zig": 2.245,
            "goose": 4.4283
          }
        },
        {
          "name": "convex_hull",
          "variant": "optimized",
          "ns": {
            "dew": 1521469,
            "c": 2265895,
            "rust": 2303021,
            "zig": 2657722,
            "goose": 3841021
          },
          "ratios": {
            "dew": 0.6715,
            "c": 1.0,
            "rust": 1.0164,
            "zig": 1.1729,
            "goose": 1.6951
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "idiomatic",
          "ns": {
            "dew": 12187201,
            "c": 11216056,
            "rust": 12076828,
            "zig": 10086275,
            "goose": 23909901
          },
          "ratios": {
            "dew": 1.0866,
            "c": 1.0,
            "rust": 1.0767,
            "zig": 0.8993,
            "goose": 2.1318
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "optimized",
          "ns": {
            "dew": 254412,
            "c": 435308,
            "rust": 310036,
            "zig": 402635,
            "goose": 519743
          },
          "ratios": {
            "dew": 0.5844,
            "c": 1.0,
            "rust": 0.7122,
            "zig": 0.9249,
            "goose": 1.194
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "idiomatic",
          "ns": {
            "dew": 603698925,
            "c": 281215653,
            "rust": 302002719,
            "zig": 272841924,
            "goose": 435363095
          },
          "ratios": {
            "dew": 2.1467,
            "c": 1.0,
            "rust": 1.0739,
            "zig": 0.9702,
            "goose": 1.5481
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "optimized",
          "ns": {
            "dew": 4632951,
            "c": 7441952,
            "rust": 8255974,
            "zig": 7385201,
            "goose": 10659790
          },
          "ratios": {
            "dew": 0.6225,
            "c": 1.0,
            "rust": 1.1094,
            "zig": 0.9924,
            "goose": 1.4324
          }
        },
        {
          "name": "triangle_raster",
          "variant": "idiomatic",
          "ns": {
            "dew": 17559037,
            "c": 11237056,
            "rust": 12721846,
            "zig": 12149081,
            "goose": 18964516
          },
          "ratios": {
            "dew": 1.5626,
            "c": 1.0,
            "rust": 1.1321,
            "zig": 1.0812,
            "goose": 1.6877
          }
        },
        {
          "name": "triangle_raster",
          "variant": "optimized",
          "ns": {
            "dew": 7892629,
            "c": 11295058,
            "rust": 12716346,
            "zig": 27728505,
            "goose": 36044731
          },
          "ratios": {
            "dew": 0.6988,
            "c": 1.0,
            "rust": 1.1258,
            "zig": 2.4549,
            "goose": 3.1912
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.957,
          "c": 1.0,
          "rust": 1.0247,
          "zig": 1.2402,
          "goose": 1.9715
        },
        "idiomatic": {
          "dew": 1.4248,
          "c": 1.0,
          "rust": 1.0767,
          "zig": 1.2063,
          "goose": 2.2285
        },
        "optimized": {
          "dew": 0.6428,
          "c": 1.0,
          "rust": 0.9751,
          "zig": 1.275,
          "goose": 1.744
        }
      },
      "buildMs": {
        "dew": 461.2,
        "c": 28.6,
        "rust": 1721.4,
        "zig": 8999.7,
        "goose": 672.7
      },
      "binKiB": {
        "dew": 319.8,
        "c": 1677.2,
        "rust": 2783.0,
        "zig": 5435.8,
        "goose": 2548.2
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
            "dew": 12768693,
            "c": 9956021,
            "rust": 11406810,
            "zig": 9948521,
            "goose": 33839420
          },
          "ratios": {
            "dew": 1.2825,
            "c": 1.0,
            "rust": 1.1457,
            "zig": 0.9992,
            "goose": 3.3989
          }
        },
        {
          "name": "bigint_mul",
          "variant": "optimized",
          "ns": {
            "dew": 4240064,
            "c": 5272143,
            "rust": 4832798,
            "zig": 5285143,
            "goose": 37212012
          },
          "ratios": {
            "dew": 0.8042,
            "c": 1.0,
            "rust": 0.9167,
            "zig": 1.0025,
            "goose": 7.0582
          }
        },
        {
          "name": "game_of_life",
          "variant": "idiomatic",
          "ns": {
            "dew": 108113750,
            "c": 120215268,
            "rust": 161313887,
            "zig": 104985355,
            "goose": 108057438
          },
          "ratios": {
            "dew": 0.8993,
            "c": 1.0,
            "rust": 1.3419,
            "zig": 0.8733,
            "goose": 0.8989
          }
        },
        {
          "name": "game_of_life",
          "variant": "optimized",
          "ns": {
            "dew": 2500012,
            "c": 2421107,
            "rust": 1934481,
            "zig": 2421566,
            "goose": 4223864
          },
          "ratios": {
            "dew": 1.0326,
            "c": 1.0,
            "rust": 0.799,
            "zig": 1.0002,
            "goose": 1.7446
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "idiomatic",
          "ns": {
            "dew": 138503426,
            "c": 109508727,
            "rust": 140546572,
            "zig": 127328212,
            "goose": 355677171
          },
          "ratios": {
            "dew": 1.2648,
            "c": 1.0,
            "rust": 1.2834,
            "zig": 1.1627,
            "goose": 3.2479
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "optimized",
          "ns": {
            "dew": 8178364,
            "c": 34608440,
            "rust": 140634825,
            "zig": 33245405,
            "goose": 120294271
          },
          "ratios": {
            "dew": 0.2363,
            "c": 1.0,
            "rust": 4.0636,
            "zig": 0.9606,
            "goose": 3.4759
          }
        },
        {
          "name": "bloom_filter",
          "variant": "idiomatic",
          "ns": {
            "dew": 9668181,
            "c": 6911187,
            "rust": 6662181,
            "zig": 6669306,
            "goose": 14155385
          },
          "ratios": {
            "dew": 1.3989,
            "c": 1.0,
            "rust": 0.964,
            "zig": 0.965,
            "goose": 2.0482
          }
        },
        {
          "name": "bloom_filter",
          "variant": "optimized",
          "ns": {
            "dew": 7158443,
            "c": 5549526,
            "rust": 4356368,
            "zig": 5327020,
            "goose": 21751091
          },
          "ratios": {
            "dew": 1.2899,
            "c": 1.0,
            "rust": 0.785,
            "zig": 0.9599,
            "goose": 3.9195
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9208,
          "c": 1.0,
          "rust": 1.205,
          "zig": 0.9876,
          "goose": 2.7643
        },
        "idiomatic": {
          "dew": 1.1952,
          "c": 1.0,
          "rust": 1.1744,
          "zig": 0.9947,
          "goose": 2.1233
        },
        "optimized": {
          "dew": 0.7093,
          "c": 1.0,
          "rust": 1.2363,
          "zig": 0.9806,
          "goose": 3.5989
        }
      },
      "buildMs": {
        "dew": 447.6,
        "c": 29.1,
        "rust": 1712.2,
        "zig": 612.3,
        "goose": 435.0
      },
      "binKiB": {
        "dew": 225.0,
        "c": 1693.9,
        "rust": 2767.6,
        "zig": 1431.5,
        "goose": 2480.9
      }
    }
  ]
};

export const BENCHMARK_DATASETS: Record<BenchArch, BenchmarkDataset> = {
  x86_64: BENCHMARKS,
  aarch64: BENCHMARKS_AARCH64,
  riscv64: BENCHMARKS_RISCV64,
};
