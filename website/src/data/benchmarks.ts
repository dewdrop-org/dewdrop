// Generated from build/benchmarks/results.json (99 cases, 12 suites, CPU 4).

export type BenchLang = 'dew' | 'c' | 'rust' | 'zig' | 'goose';
export type BenchScope = 'all' | 'idiomatic' | 'optimized';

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
  totalCases: number;
  idiomaticCases: number;
  optimizedCases: number;
  summary: Record<BenchScope, Record<BenchLang, number>>;
  buildSummary: {
    medianCompileMs: Record<BenchLang, number>;
    medianBinKiB: Record<BenchLang, number>;
    peakRssMiB: Record<BenchLang, number>;
    selfHost: SelfHostStat[];
  };
  suites: BenchSuite[];
}

export const BENCHMARKS: BenchmarkDataset = {
  "cpu": "Ryzen 7 8845HS",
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
