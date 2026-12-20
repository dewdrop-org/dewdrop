// Generated from multi-machine benchmark runs (99 cases, 12 suites, 6 languages: Dewdrop, Dewdrop C, C, Rust, Zig, Goose).

export type BenchLang = 'dew' | 'dew_cc' | 'c' | 'rust' | 'zig' | 'goose';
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

// Generated from build/benchmarks/results.json (99 cases, 12 suites, Ryzen 7 8845HS CPU 4).
export const BENCHMARKS: BenchmarkDataset = {
  "cpu": "Ryzen 7 8845HS (Linux x86-64)",
  "resultsFile": "RESULTS.md",
  "totalCases": 99,
  "idiomaticCases": 51,
  "optimizedCases": 48,
  "summary": {
    "all": {
      "dew": 0.8721,
      "dew_cc": 1.4719,
      "c": 1.0,
      "rust": 1.0363,
      "zig": 1.0949,
      "goose": 1.2835
    },
    "idiomatic": {
      "dew": 0.8042,
      "dew_cc": 1.186,
      "c": 1.0,
      "rust": 1.0656,
      "zig": 1.1917,
      "goose": 1.084
    },
    "optimized": {
      "dew": 0.9504,
      "dew_cc": 1.8517,
      "c": 1.0,
      "rust": 1.0059,
      "zig": 1.0006,
      "goose": 1.5359
    }
  },
  "buildSummary": {
    "medianCompileMs": {
      "dew": 17.7,
      "dew_cc": 23.5,
      "c": 364.6,
      "rust": 2025.0,
      "zig": 770.2,
      "goose": 537.0
    },
    "medianBinKiB": {
      "dew": 220.3,
      "dew_cc": 115.9,
      "c": 33.7,
      "rust": 1981.9,
      "zig": 1204.7,
      "goose": 99.3
    },
    "peakRssMiB": {
      "dew": 8.3,
      "dew_cc": 8.5,
      "c": 140.1,
      "rust": 192.4,
      "zig": 152.6,
      "goose": 74.2
    },
    "selfHost": [
      {
        "target": "x86_64 rel",
        "time": "1055.2 ms",
        "rss": "22.8 MiB"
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
            "dew": 2622965,
            "dew_cc": 2493565,
            "c": 1574016,
            "rust": 1944489,
            "zig": 1415583,
            "goose": 2395177
          },
          "ratios": {
            "dew": 1.6664,
            "dew_cc": 1.5842,
            "c": 1.0,
            "rust": 1.2354,
            "zig": 0.8993,
            "goose": 1.5217
          }
        },
        {
          "name": "nbody",
          "variant": "optimized",
          "ns": {
            "dew": 1083910,
            "dew_cc": 2490615,
            "c": 1033070,
            "rust": 1045091,
            "zig": 1069923,
            "goose": 2243031
          },
          "ratios": {
            "dew": 1.0492,
            "dew_cc": 2.4109,
            "c": 1.0,
            "rust": 1.0116,
            "zig": 1.0357,
            "goose": 2.1712
          }
        },
        {
          "name": "mandelbrot",
          "variant": "idiomatic",
          "ns": {
            "dew": 2260922,
            "dew_cc": 8300692,
            "c": 8017381,
            "rust": 9437448,
            "zig": 9434202,
            "goose": 8966302
          },
          "ratios": {
            "dew": 0.282,
            "dew_cc": 1.0353,
            "c": 1.0,
            "rust": 1.1771,
            "zig": 1.1767,
            "goose": 1.1184
          }
        },
        {
          "name": "mandelbrot",
          "variant": "optimized",
          "ns": {
            "dew": 316480,
            "dew_cc": 769276,
            "c": 301273,
            "rust": 327750,
            "zig": 357845,
            "goose": 984104
          },
          "ratios": {
            "dew": 1.0505,
            "dew_cc": 2.5534,
            "c": 1.0,
            "rust": 1.0879,
            "zig": 1.1878,
            "goose": 3.2665
          }
        },
        {
          "name": "matmul",
          "variant": "idiomatic",
          "ns": {
            "dew": 192378,
            "dew_cc": 192314,
            "c": 1493881,
            "rust": 1478534,
            "zig": 1489811,
            "goose": 1936233
          },
          "ratios": {
            "dew": 0.1288,
            "dew_cc": 0.1287,
            "c": 1.0,
            "rust": 0.9897,
            "zig": 0.9973,
            "goose": 1.2961
          }
        },
        {
          "name": "matmul",
          "variant": "optimized",
          "ns": {
            "dew": 67321,
            "dew_cc": 192098,
            "c": 67167,
            "rust": 72998,
            "zig": 69520,
            "goose": 266368
          },
          "ratios": {
            "dew": 1.0023,
            "dew_cc": 2.86,
            "c": 1.0,
            "rust": 1.0868,
            "zig": 1.035,
            "goose": 3.9658
          }
        },
        {
          "name": "spectral_norm",
          "variant": "idiomatic",
          "ns": {
            "dew": 2223423,
            "dew_cc": 2252265,
            "c": 6177324,
            "rust": 6284605,
            "zig": 6384708,
            "goose": 6598013
          },
          "ratios": {
            "dew": 0.3599,
            "dew_cc": 0.3646,
            "c": 1.0,
            "rust": 1.0174,
            "zig": 1.0336,
            "goose": 1.0681
          }
        },
        {
          "name": "spectral_norm",
          "variant": "optimized",
          "ns": {
            "dew": 1561981,
            "dew_cc": 2256553,
            "c": 1518277,
            "rust": 1518536,
            "zig": 1520657,
            "goose": 3197509
          },
          "ratios": {
            "dew": 1.0288,
            "dew_cc": 1.4863,
            "c": 1.0,
            "rust": 1.0002,
            "zig": 1.0016,
            "goose": 2.106
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "idiomatic",
          "ns": {
            "dew": 545925,
            "dew_cc": 813346,
            "c": 477025,
            "rust": 520256,
            "zig": 529587,
            "goose": 626858
          },
          "ratios": {
            "dew": 1.1444,
            "dew_cc": 1.705,
            "c": 1.0,
            "rust": 1.0906,
            "zig": 1.1102,
            "goose": 1.3141
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "optimized",
          "ns": {
            "dew": 140798,
            "dew_cc": 811002,
            "c": 140023,
            "rust": 128348,
            "zig": 126262,
            "goose": 335398
          },
          "ratios": {
            "dew": 1.0055,
            "dew_cc": 5.7919,
            "c": 1.0,
            "rust": 0.9166,
            "zig": 0.9017,
            "goose": 2.3953
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7006,
          "dew_cc": 1.3486,
          "c": 1.0,
          "rust": 1.0576,
          "zig": 1.0337,
          "goose": 1.8377
        },
        "idiomatic": {
          "dew": 0.4779,
          "dew_cc": 0.6662,
          "c": 1.0,
          "rust": 1.0981,
          "zig": 1.039,
          "goose": 1.2536
        },
        "optimized": {
          "dew": 1.0271,
          "dew_cc": 2.7297,
          "c": 1.0,
          "rust": 1.0186,
          "zig": 1.0283,
          "goose": 2.6939
        }
      },
      "buildMs": {
        "dew": 47.9,
        "dew_cc": 37.3,
        "c": 380.7,
        "rust": 2771.7,
        "zig": 2956.3,
        "goose": 607.4
      },
      "binKiB": {
        "dew": 222.3,
        "dew_cc": 119.6,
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
            "dew": 507996,
            "dew_cc": 1273713,
            "c": 696281,
            "rust": 1074334,
            "zig": 1581987,
            "goose": 1049837
          },
          "ratios": {
            "dew": 0.7296,
            "dew_cc": 1.8293,
            "c": 1.0,
            "rust": 1.543,
            "zig": 2.2721,
            "goose": 1.5078
          }
        },
        {
          "name": "sieve",
          "variant": "optimized",
          "ns": {
            "dew": 150155,
            "dew_cc": 382597,
            "c": 136838,
            "rust": 136862,
            "zig": 136219,
            "goose": 262928
          },
          "ratios": {
            "dew": 1.0973,
            "dew_cc": 2.796,
            "c": 1.0,
            "rust": 1.0002,
            "zig": 0.9955,
            "goose": 1.9215
          }
        },
        {
          "name": "sha256",
          "variant": "idiomatic",
          "ns": {
            "dew": 735008,
            "dew_cc": 1297614,
            "c": 714290,
            "rust": 715194,
            "zig": 693529,
            "goose": 661091
          },
          "ratios": {
            "dew": 1.029,
            "dew_cc": 1.8166,
            "c": 1.0,
            "rust": 1.0013,
            "zig": 0.9709,
            "goose": 0.9255
          }
        },
        {
          "name": "sha256",
          "variant": "optimized",
          "ns": {
            "dew": 639539,
            "dew_cc": 1090359,
            "c": 627496,
            "rust": 635832,
            "zig": 590732,
            "goose": 636973
          },
          "ratios": {
            "dew": 1.0192,
            "dew_cc": 1.7376,
            "c": 1.0,
            "rust": 1.0133,
            "zig": 0.9414,
            "goose": 1.0151
          }
        },
        {
          "name": "chacha20",
          "variant": "idiomatic",
          "ns": {
            "dew": 1584165,
            "dew_cc": 2275835,
            "c": 1247336,
            "rust": 1213850,
            "zig": 1179938,
            "goose": 1538093
          },
          "ratios": {
            "dew": 1.27,
            "dew_cc": 1.8246,
            "c": 1.0,
            "rust": 0.9732,
            "zig": 0.946,
            "goose": 1.2331
          }
        },
        {
          "name": "chacha20",
          "variant": "optimized",
          "ns": {
            "dew": 279464,
            "dew_cc": 2273938,
            "c": 252629,
            "rust": 250223,
            "zig": 249350,
            "goose": 533736
          },
          "ratios": {
            "dew": 1.1062,
            "dew_cc": 9.0011,
            "c": 1.0,
            "rust": 0.9905,
            "zig": 0.987,
            "goose": 2.1127
          }
        },
        {
          "name": "fft",
          "variant": "idiomatic",
          "ns": {
            "dew": 130885,
            "dew_cc": 143201,
            "c": 128628,
            "rust": 133624,
            "zig": 130598,
            "goose": 123758
          },
          "ratios": {
            "dew": 1.0175,
            "dew_cc": 1.1133,
            "c": 1.0,
            "rust": 1.0388,
            "zig": 1.0153,
            "goose": 0.9621
          }
        },
        {
          "name": "fft",
          "variant": "optimized",
          "ns": {
            "dew": 59069,
            "dew_cc": 84460,
            "c": 55368,
            "rust": 53364,
            "zig": 55018,
            "goose": 89739
          },
          "ratios": {
            "dew": 1.0668,
            "dew_cc": 1.5254,
            "c": 1.0,
            "rust": 0.9638,
            "zig": 0.9937,
            "goose": 1.6208
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0314,
          "dew_cc": 2.1463,
          "c": 1.0,
          "rust": 1.053,
          "zig": 1.0869,
          "goose": 1.3504
        },
        "idiomatic": {
          "dew": 0.9925,
          "dew_cc": 1.6119,
          "c": 1.0,
          "rust": 1.1179,
          "zig": 1.2065,
          "goose": 1.1343
        },
        "optimized": {
          "dew": 1.0718,
          "dew_cc": 2.8579,
          "c": 1.0,
          "rust": 0.9918,
          "zig": 0.9791,
          "goose": 1.6076
        }
      },
      "buildMs": {
        "dew": 17.4,
        "dew_cc": 31.6,
        "c": 449.6,
        "rust": 2037.3,
        "zig": 684.0,
        "goose": 496.8
      },
      "binKiB": {
        "dew": 206.3,
        "dew_cc": 120.1,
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
            "dew": 108049,
            "dew_cc": 106171,
            "c": 117161,
            "rust": 89361,
            "zig": 67187,
            "goose": 70788
          },
          "ratios": {
            "dew": 0.9222,
            "dew_cc": 0.9062,
            "c": 1.0,
            "rust": 0.7627,
            "zig": 0.5735,
            "goose": 0.6042
          }
        },
        {
          "name": "json_parse",
          "variant": "optimized",
          "ns": {
            "dew": 59377,
            "dew_cc": 106411,
            "c": 54316,
            "rust": 52063,
            "zig": 50401,
            "goose": 59877
          },
          "ratios": {
            "dew": 1.0932,
            "dew_cc": 1.9591,
            "c": 1.0,
            "rust": 0.9585,
            "zig": 0.9279,
            "goose": 1.1024
          }
        },
        {
          "name": "csv_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 368110,
            "dew_cc": 399787,
            "c": 439034,
            "rust": 549633,
            "zig": 437800,
            "goose": 387012
          },
          "ratios": {
            "dew": 0.8385,
            "dew_cc": 0.9106,
            "c": 1.0,
            "rust": 1.2519,
            "zig": 0.9972,
            "goose": 0.8815
          }
        },
        {
          "name": "csv_parse",
          "variant": "optimized",
          "ns": {
            "dew": 248731,
            "dew_cc": 400241,
            "c": 218296,
            "rust": 212163,
            "zig": 264625,
            "goose": 370322
          },
          "ratios": {
            "dew": 1.1394,
            "dew_cc": 1.8335,
            "c": 1.0,
            "rust": 0.9719,
            "zig": 1.2122,
            "goose": 1.6964
          }
        },
        {
          "name": "base64",
          "variant": "idiomatic",
          "ns": {
            "dew": 280960,
            "dew_cc": 300499,
            "c": 219332,
            "rust": 274397,
            "zig": 214578,
            "goose": 247733
          },
          "ratios": {
            "dew": 1.281,
            "dew_cc": 1.3701,
            "c": 1.0,
            "rust": 1.2511,
            "zig": 0.9783,
            "goose": 1.1295
          }
        },
        {
          "name": "base64",
          "variant": "optimized",
          "ns": {
            "dew": 130980,
            "dew_cc": 237799,
            "c": 196279,
            "rust": 197256,
            "zig": 192147,
            "goose": 182305
          },
          "ratios": {
            "dew": 0.6673,
            "dew_cc": 1.2115,
            "c": 1.0,
            "rust": 1.005,
            "zig": 0.9789,
            "goose": 0.9288
          }
        },
        {
          "name": "lz_compress",
          "variant": "idiomatic",
          "ns": {
            "dew": 263670,
            "dew_cc": 289183,
            "c": 189711,
            "rust": 247617,
            "zig": 196886,
            "goose": 265259
          },
          "ratios": {
            "dew": 1.3899,
            "dew_cc": 1.5243,
            "c": 1.0,
            "rust": 1.3052,
            "zig": 1.0378,
            "goose": 1.3982
          }
        },
        {
          "name": "lz_compress",
          "variant": "optimized",
          "ns": {
            "dew": 192587,
            "dew_cc": 177614,
            "c": 168720,
            "rust": 168070,
            "zig": 168069,
            "goose": 213828
          },
          "ratios": {
            "dew": 1.1415,
            "dew_cc": 1.0527,
            "c": 1.0,
            "rust": 0.9961,
            "zig": 0.9961,
            "goose": 1.2674
          }
        },
        {
          "name": "expr_eval",
          "variant": "idiomatic",
          "ns": {
            "dew": 356952,
            "dew_cc": 951184,
            "c": 250097,
            "rust": 263810,
            "zig": 236882,
            "goose": 330169
          },
          "ratios": {
            "dew": 1.4273,
            "dew_cc": 3.8033,
            "c": 1.0,
            "rust": 1.0548,
            "zig": 0.9472,
            "goose": 1.3202
          }
        },
        {
          "name": "expr_eval",
          "variant": "optimized",
          "ns": {
            "dew": 238255,
            "dew_cc": 307264,
            "c": 197945,
            "rust": 245975,
            "zig": 214648,
            "goose": 271821
          },
          "ratios": {
            "dew": 1.2036,
            "dew_cc": 1.5523,
            "c": 1.0,
            "rust": 1.2426,
            "zig": 1.0844,
            "goose": 1.3732
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0842,
          "dew_cc": 1.4684,
          "c": 1.0,
          "rust": 1.0666,
          "zig": 0.9584,
          "goose": 1.1287
        },
        "idiomatic": {
          "dew": 1.1446,
          "dew_cc": 1.4565,
          "c": 1.0,
          "rust": 1.1046,
          "zig": 0.8873,
          "goose": 1.0212
        },
        "optimized": {
          "dew": 1.0269,
          "dew_cc": 1.4804,
          "c": 1.0,
          "rust": 1.0299,
          "zig": 1.0353,
          "goose": 1.2476
        }
      },
      "buildMs": {
        "dew": 21.0,
        "dew_cc": 22.8,
        "c": 384.5,
        "rust": 2072.1,
        "zig": 1301.0,
        "goose": 623.8
      },
      "binKiB": {
        "dew": 226.3,
        "dew_cc": 115.9,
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
            "dew": 984941,
            "dew_cc": 4059719,
            "c": 3830044,
            "rust": 943872,
            "zig": 3860094,
            "goose": 1350730
          },
          "ratios": {
            "dew": 0.2572,
            "dew_cc": 1.06,
            "c": 1.0,
            "rust": 0.2464,
            "zig": 1.0078,
            "goose": 0.3527
          }
        },
        {
          "name": "sort_u64",
          "variant": "optimized",
          "ns": {
            "dew": 379279,
            "dew_cc": 619301,
            "c": 473620,
            "rust": 495906,
            "zig": 480907,
            "goose": 566158
          },
          "ratios": {
            "dew": 0.8008,
            "dew_cc": 1.3076,
            "c": 1.0,
            "rust": 1.0471,
            "zig": 1.0154,
            "goose": 1.1954
          }
        },
        {
          "name": "sort_u32",
          "variant": "idiomatic",
          "ns": {
            "dew": 934476,
            "dew_cc": 4074654,
            "c": 3768806,
            "rust": 938642,
            "zig": 3525392,
            "goose": 1330959
          },
          "ratios": {
            "dew": 0.248,
            "dew_cc": 1.0812,
            "c": 1.0,
            "rust": 0.2491,
            "zig": 0.9354,
            "goose": 0.3532
          }
        },
        {
          "name": "sort_u32",
          "variant": "optimized",
          "ns": {
            "dew": 321576,
            "dew_cc": 466913,
            "c": 301697,
            "rust": 311700,
            "zig": 297619,
            "goose": 370598
          },
          "ratios": {
            "dew": 1.0659,
            "dew_cc": 1.5476,
            "c": 1.0,
            "rust": 1.0332,
            "zig": 0.9865,
            "goose": 1.2284
          }
        },
        {
          "name": "binary_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 6612321,
            "dew_cc": 7235010,
            "c": 6434848,
            "rust": 6329344,
            "zig": 6562427,
            "goose": 6553986
          },
          "ratios": {
            "dew": 1.0276,
            "dew_cc": 1.1243,
            "c": 1.0,
            "rust": 0.9836,
            "zig": 1.0198,
            "goose": 1.0185
          }
        },
        {
          "name": "binary_search",
          "variant": "optimized",
          "ns": {
            "dew": 1917015,
            "dew_cc": 1893180,
            "c": 1874452,
            "rust": 1856293,
            "zig": 1852939,
            "goose": 2077813
          },
          "ratios": {
            "dew": 1.0227,
            "dew_cc": 1.01,
            "c": 1.0,
            "rust": 0.9903,
            "zig": 0.9885,
            "goose": 1.1085
          }
        },
        {
          "name": "string_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 1373184,
            "dew_cc": 1247421,
            "c": 2714937,
            "rust": 3066430,
            "zig": 2640257,
            "goose": 4000975
          },
          "ratios": {
            "dew": 0.5058,
            "dew_cc": 0.4595,
            "c": 1.0,
            "rust": 1.1295,
            "zig": 0.9725,
            "goose": 1.4737
          }
        },
        {
          "name": "string_search",
          "variant": "optimized",
          "ns": {
            "dew": 139516,
            "dew_cc": 1250413,
            "c": 247463,
            "rust": 247113,
            "zig": 247091,
            "goose": 2263025
          },
          "ratios": {
            "dew": 0.5638,
            "dew_cc": 5.0529,
            "c": 1.0,
            "rust": 0.9986,
            "zig": 0.9985,
            "goose": 9.1449
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.5978,
          "dew_cc": 1.254,
          "c": 1.0,
          "rust": 0.7209,
          "zig": 0.9902,
          "goose": 1.1365
        },
        "idiomatic": {
          "dew": 0.4267,
          "dew_cc": 0.8772,
          "c": 1.0,
          "rust": 0.511,
          "zig": 0.9833,
          "goose": 0.6575
        },
        "optimized": {
          "dew": 0.8376,
          "dew_cc": 1.7927,
          "c": 1.0,
          "rust": 1.017,
          "zig": 0.9972,
          "goose": 1.9642
        }
      },
      "buildMs": {
        "dew": 91.3,
        "dew_cc": 21.7,
        "c": 348.1,
        "rust": 2114.2,
        "zig": 912.3,
        "goose": 490.2
      },
      "binKiB": {
        "dew": 458.0,
        "dew_cc": 111.9,
        "c": 29.6,
        "rust": 1983.2,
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
            "dew": 910098,
            "dew_cc": 853608,
            "c": 485182,
            "rust": 703798,
            "zig": 845791,
            "goose": 834195
          },
          "ratios": {
            "dew": 1.8758,
            "dew_cc": 1.7594,
            "c": 1.0,
            "rust": 1.4506,
            "zig": 1.7432,
            "goose": 1.7193
          }
        },
        {
          "name": "dijkstra",
          "variant": "optimized",
          "ns": {
            "dew": 366719,
            "dew_cc": 785456,
            "c": 363993,
            "rust": 360065,
            "zig": 360863,
            "goose": 394797
          },
          "ratios": {
            "dew": 1.0075,
            "dew_cc": 2.1579,
            "c": 1.0,
            "rust": 0.9892,
            "zig": 0.9914,
            "goose": 1.0846
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "idiomatic",
          "ns": {
            "dew": 753615,
            "dew_cc": 2635540,
            "c": 2384000,
            "rust": 677710,
            "zig": 2413621,
            "goose": 935427
          },
          "ratios": {
            "dew": 0.3161,
            "dew_cc": 1.1055,
            "c": 1.0,
            "rust": 0.2843,
            "zig": 1.0124,
            "goose": 0.3924
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "optimized",
          "ns": {
            "dew": 219977,
            "dew_cc": 260813,
            "c": 198179,
            "rust": 194971,
            "zig": 202140,
            "goose": 215682
          },
          "ratios": {
            "dew": 1.11,
            "dew_cc": 1.316,
            "c": 1.0,
            "rust": 0.9838,
            "zig": 1.02,
            "goose": 1.0883
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "idiomatic",
          "ns": {
            "dew": 618389,
            "dew_cc": 510369,
            "c": 264754,
            "rust": 349903,
            "zig": 476836,
            "goose": 393403
          },
          "ratios": {
            "dew": 2.3357,
            "dew_cc": 1.9277,
            "c": 1.0,
            "rust": 1.3216,
            "zig": 1.8011,
            "goose": 1.4859
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "optimized",
          "ns": {
            "dew": 117259,
            "dew_cc": 400285,
            "c": 107391,
            "rust": 120823,
            "zig": 98411,
            "goose": 230418
          },
          "ratios": {
            "dew": 1.0919,
            "dew_cc": 3.7274,
            "c": 1.0,
            "rust": 1.1251,
            "zig": 0.9164,
            "goose": 2.1456
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0915,
          "dew_cc": 1.8469,
          "c": 1.0,
          "rust": 0.9175,
          "zig": 1.1973,
          "goose": 1.168
        },
        "idiomatic": {
          "dew": 1.1147,
          "dew_cc": 1.5535,
          "c": 1.0,
          "rust": 0.8168,
          "zig": 1.4703,
          "goose": 1.0008
        },
        "optimized": {
          "dew": 1.0688,
          "dew_cc": 2.1957,
          "c": 1.0,
          "rust": 1.0307,
          "zig": 0.9749,
          "goose": 1.3631
        }
      },
      "buildMs": {
        "dew": 25.6,
        "dew_cc": 22.3,
        "c": 194.9,
        "rust": 1906.4,
        "zig": 763.5,
        "goose": 577.1
      },
      "binKiB": {
        "dew": 270.3,
        "dew_cc": 111.9,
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
            "dew": 2633509,
            "dew_cc": 2938349,
            "c": 3261583,
            "rust": 1807807,
            "zig": 4476475,
            "goose": 2263972
          },
          "ratios": {
            "dew": 0.8074,
            "dew_cc": 0.9009,
            "c": 1.0,
            "rust": 0.5543,
            "zig": 1.3725,
            "goose": 0.6941
          }
        },
        {
          "name": "hashmap_u64",
          "variant": "optimized",
          "ns": {
            "dew": 1100522,
            "dew_cc": 1166379,
            "c": 1046322,
            "rust": 1054456,
            "zig": 1051692,
            "goose": 1101933
          },
          "ratios": {
            "dew": 1.0518,
            "dew_cc": 1.1147,
            "c": 1.0,
            "rust": 1.0078,
            "zig": 1.0051,
            "goose": 1.0531
          }
        },
        {
          "name": "hashmap_str",
          "variant": "idiomatic",
          "ns": {
            "dew": 464847,
            "dew_cc": 733622,
            "c": 391051,
            "rust": 1640348,
            "zig": 324506,
            "goose": 280637
          },
          "ratios": {
            "dew": 1.1887,
            "dew_cc": 1.876,
            "c": 1.0,
            "rust": 4.1947,
            "zig": 0.8298,
            "goose": 0.7176
          }
        },
        {
          "name": "hashmap_str",
          "variant": "optimized",
          "ns": {
            "dew": 171931,
            "dew_cc": 193677,
            "c": 165943,
            "rust": 154707,
            "zig": 149393,
            "goose": 240418
          },
          "ratios": {
            "dew": 1.0361,
            "dew_cc": 1.1671,
            "c": 1.0,
            "rust": 0.9323,
            "zig": 0.9003,
            "goose": 1.4488
          }
        },
        {
          "name": "btree_ordered",
          "variant": "stdlib",
          "ns": {
            "dew": 3578595,
            "dew_cc": 4994326,
            "c": 4181200,
            "rust": 3585608,
            "zig": 4334903,
            "goose": 4120286
          },
          "ratios": {
            "dew": 0.8559,
            "dew_cc": 1.1945,
            "c": 1.0,
            "rust": 0.8576,
            "zig": 1.0368,
            "goose": 0.9854
          }
        },
        {
          "name": "bitset_ops",
          "variant": "idiomatic",
          "ns": {
            "dew": 541464,
            "dew_cc": 4571126,
            "c": 734284,
            "rust": 758570,
            "zig": 2126702,
            "goose": 2908896
          },
          "ratios": {
            "dew": 0.7374,
            "dew_cc": 6.2253,
            "c": 1.0,
            "rust": 1.0331,
            "zig": 2.8963,
            "goose": 3.9615
          }
        },
        {
          "name": "bitset_ops",
          "variant": "optimized",
          "ns": {
            "dew": 455185,
            "dew_cc": 544195,
            "c": 562835,
            "rust": 570302,
            "zig": 564889,
            "goose": 465982
          },
          "ratios": {
            "dew": 0.8087,
            "dew_cc": 0.9669,
            "c": 1.0,
            "rust": 1.0133,
            "zig": 1.0036,
            "goose": 0.8279
          }
        },
        {
          "name": "lru_cache",
          "variant": "stdlib",
          "ns": {
            "dew": 1374772,
            "dew_cc": 865468,
            "c": 597168,
            "rust": 667003,
            "zig": 2628269,
            "goose": 908615
          },
          "ratios": {
            "dew": 2.3022,
            "dew_cc": 1.4493,
            "c": 1.0,
            "rust": 1.1169,
            "zig": 4.4012,
            "goose": 1.5215
          }
        },
        {
          "name": "fenwick_tree",
          "variant": "stdlib",
          "ns": {
            "dew": 2735012,
            "dew_cc": 2482976,
            "c": 3602306,
            "rust": 2770670,
            "zig": 3674462,
            "goose": 2990455
          },
          "ratios": {
            "dew": 0.7592,
            "dew_cc": 0.6893,
            "c": 1.0,
            "rust": 0.7691,
            "zig": 1.02,
            "goose": 0.8302
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9923,
          "dew_cc": 1.3588,
          "c": 1.0,
          "rust": 1.0597,
          "zig": 1.3402,
          "goose": 1.1341
        },
        "idiomatic": {
          "dew": 1.0096,
          "dew_cc": 1.5245,
          "c": 1.0,
          "rust": 1.0998,
          "zig": 1.5765,
          "goose": 1.1616
        },
        "optimized": {
          "dew": 0.9588,
          "dew_cc": 1.0795,
          "c": 1.0,
          "rust": 0.9837,
          "zig": 0.9684,
          "goose": 1.081
        }
      },
      "buildMs": {
        "dew": 18.0,
        "dew_cc": 26.5,
        "c": 395.4,
        "rust": 2276.3,
        "zig": 958.4,
        "goose": 628.6
      },
      "binKiB": {
        "dew": 226.3,
        "dew_cc": 123.9,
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
            "dew": 130920,
            "dew_cc": 165109,
            "c": 106193,
            "rust": 339896,
            "zig": 230748,
            "goose": 206329
          },
          "ratios": {
            "dew": 1.2328,
            "dew_cc": 1.5548,
            "c": 1.0,
            "rust": 3.2007,
            "zig": 2.1729,
            "goose": 1.943
          }
        },
        {
          "name": "lu_solve",
          "variant": "optimized",
          "ns": {
            "dew": 73555,
            "dew_cc": 114867,
            "c": 85981,
            "rust": 79778,
            "zig": 69215,
            "goose": 184844
          },
          "ratios": {
            "dew": 0.8555,
            "dew_cc": 1.336,
            "c": 1.0,
            "rust": 0.9279,
            "zig": 0.805,
            "goose": 2.1498
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "idiomatic",
          "ns": {
            "dew": 177157,
            "dew_cc": 198574,
            "c": 260079,
            "rust": 263250,
            "zig": 841733,
            "goose": 558253
          },
          "ratios": {
            "dew": 0.6812,
            "dew_cc": 0.7635,
            "c": 1.0,
            "rust": 1.0122,
            "zig": 3.2365,
            "goose": 2.1465
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "optimized",
          "ns": {
            "dew": 106637,
            "dew_cc": 151189,
            "c": 113616,
            "rust": 106113,
            "zig": 108734,
            "goose": 187651
          },
          "ratios": {
            "dew": 0.9386,
            "dew_cc": 1.3307,
            "c": 1.0,
            "rust": 0.934,
            "zig": 0.957,
            "goose": 1.6516
          }
        },
        {
          "name": "prefix_hist",
          "variant": "idiomatic",
          "ns": {
            "dew": 97277,
            "dew_cc": 179557,
            "c": 122223,
            "rust": 136966,
            "zig": 704862,
            "goose": 137046
          },
          "ratios": {
            "dew": 0.7959,
            "dew_cc": 1.4691,
            "c": 1.0,
            "rust": 1.1206,
            "zig": 5.767,
            "goose": 1.1213
          }
        },
        {
          "name": "prefix_hist",
          "variant": "optimized",
          "ns": {
            "dew": 158834,
            "dew_cc": 191772,
            "c": 94861,
            "rust": 95064,
            "zig": 102747,
            "goose": 89403
          },
          "ratios": {
            "dew": 1.6744,
            "dew_cc": 2.0216,
            "c": 1.0,
            "rust": 1.0021,
            "zig": 1.0831,
            "goose": 0.9425
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "idiomatic",
          "ns": {
            "dew": 1217809,
            "dew_cc": 4207834,
            "c": 3787280,
            "rust": 3145303,
            "zig": 3143041,
            "goose": 3911698
          },
          "ratios": {
            "dew": 0.3216,
            "dew_cc": 1.111,
            "c": 1.0,
            "rust": 0.8305,
            "zig": 0.8299,
            "goose": 1.0329
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "optimized",
          "ns": {
            "dew": 1046523,
            "dew_cc": 4194175,
            "c": 1335147,
            "rust": 1335960,
            "zig": 1332752,
            "goose": 2420698
          },
          "ratios": {
            "dew": 0.7838,
            "dew_cc": 3.1414,
            "c": 1.0,
            "rust": 1.0006,
            "zig": 0.9982,
            "goose": 1.8131
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8306,
          "dew_cc": 1.4706,
          "c": 1.0,
          "rust": 1.1279,
          "zig": 1.5169,
          "goose": 1.5253
        },
        "idiomatic": {
          "dew": 0.6809,
          "dew_cc": 1.1798,
          "c": 1.0,
          "rust": 1.3177,
          "zig": 2.4086,
          "goose": 1.4825
        },
        "optimized": {
          "dew": 1.0132,
          "dew_cc": 1.833,
          "c": 1.0,
          "rust": 0.9655,
          "zig": 0.9553,
          "goose": 1.5695
        }
      },
      "buildMs": {
        "dew": 12.9,
        "dew_cc": 24.1,
        "c": 361.5,
        "rust": 1973.2,
        "zig": 626.4,
        "goose": 392.8
      },
      "binKiB": {
        "dew": 202.3,
        "dew_cc": 119.9,
        "c": 33.7,
        "rust": 1977.1,
        "zig": 1168.6,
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
            "dew": 1762497,
            "dew_cc": 1770661,
            "c": 1778949,
            "rust": 1757669,
            "zig": 1760349,
            "goose": 1768163
          },
          "ratios": {
            "dew": 0.9908,
            "dew_cc": 0.9953,
            "c": 1.0,
            "rust": 0.988,
            "zig": 0.9895,
            "goose": 0.9939
          }
        },
        {
          "name": "crc32",
          "variant": "optimized",
          "ns": {
            "dew": 322803,
            "dew_cc": 357538,
            "c": 320557,
            "rust": 492311,
            "zig": 310825,
            "goose": 290394
          },
          "ratios": {
            "dew": 1.007,
            "dew_cc": 1.1154,
            "c": 1.0,
            "rust": 1.5358,
            "zig": 0.9696,
            "goose": 0.9059
          }
        },
        {
          "name": "xxhash64",
          "variant": "idiomatic",
          "ns": {
            "dew": 56269,
            "dew_cc": 56712,
            "c": 57072,
            "rust": 228818,
            "zig": 56464,
            "goose": 196845
          },
          "ratios": {
            "dew": 0.9859,
            "dew_cc": 0.9937,
            "c": 1.0,
            "rust": 4.0093,
            "zig": 0.9893,
            "goose": 3.4491
          }
        },
        {
          "name": "xxhash64",
          "variant": "optimized",
          "ns": {
            "dew": 56542,
            "dew_cc": 56731,
            "c": 57493,
            "rust": 56343,
            "zig": 56419,
            "goose": 186630
          },
          "ratios": {
            "dew": 0.9835,
            "dew_cc": 0.9867,
            "c": 1.0,
            "rust": 0.98,
            "zig": 0.9813,
            "goose": 3.2461
          }
        },
        {
          "name": "varint_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 1271148,
            "dew_cc": 1196355,
            "c": 1080165,
            "rust": 1263246,
            "zig": 1115755,
            "goose": 1238845
          },
          "ratios": {
            "dew": 1.1768,
            "dew_cc": 1.1076,
            "c": 1.0,
            "rust": 1.1695,
            "zig": 1.0329,
            "goose": 1.1469
          }
        },
        {
          "name": "varint_codec",
          "variant": "optimized",
          "ns": {
            "dew": 901101,
            "dew_cc": 819499,
            "c": 842477,
            "rust": 848668,
            "zig": 855621,
            "goose": 729603
          },
          "ratios": {
            "dew": 1.0696,
            "dew_cc": 0.9727,
            "c": 1.0,
            "rust": 1.0073,
            "zig": 1.0156,
            "goose": 0.866
          }
        },
        {
          "name": "utf8_count",
          "variant": "idiomatic",
          "ns": {
            "dew": 152957,
            "dew_cc": 147878,
            "c": 158328,
            "rust": 184130,
            "zig": 182003,
            "goose": 128838
          },
          "ratios": {
            "dew": 0.9661,
            "dew_cc": 0.934,
            "c": 1.0,
            "rust": 1.163,
            "zig": 1.1495,
            "goose": 0.8137
          }
        },
        {
          "name": "utf8_count",
          "variant": "optimized",
          "ns": {
            "dew": 24953,
            "dew_cc": 148205,
            "c": 23150,
            "rust": 22305,
            "zig": 23116,
            "goose": 50869
          },
          "ratios": {
            "dew": 1.0779,
            "dew_cc": 6.4019,
            "c": 1.0,
            "rust": 0.9635,
            "zig": 0.9985,
            "goose": 2.1974
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0301,
          "dew_cc": 1.2757,
          "c": 1.0,
          "rust": 1.2942,
          "zig": 1.0145,
          "goose": 1.4342
        },
        "idiomatic": {
          "dew": 1.0266,
          "dew_cc": 1.0057,
          "c": 1.0,
          "rust": 1.5235,
          "zig": 1.0384,
          "goose": 1.3374
        },
        "optimized": {
          "dew": 1.0337,
          "dew_cc": 1.618,
          "c": 1.0,
          "rust": 1.0994,
          "zig": 0.9911,
          "goose": 1.538
        }
      },
      "buildMs": {
        "dew": 12.2,
        "dew_cc": 21.1,
        "c": 305.0,
        "rust": 2012.8,
        "zig": 558.8,
        "goose": 359.0
      },
      "binKiB": {
        "dew": 186.3,
        "dew_cc": 107.7,
        "c": 25.2,
        "rust": 1972.6,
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
            "dew": 51728,
            "dew_cc": 304010,
            "c": 280782,
            "rust": 294229,
            "zig": 309666,
            "goose": 237687
          },
          "ratios": {
            "dew": 0.1842,
            "dew_cc": 1.0827,
            "c": 1.0,
            "rust": 1.0479,
            "zig": 1.1029,
            "goose": 0.8465
          }
        },
        {
          "name": "knapsack_dp",
          "variant": "optimized",
          "ns": {
            "dew": 43523,
            "dew_cc": 225015,
            "c": 45089,
            "rust": 42523,
            "zig": 40615,
            "goose": 149259
          },
          "ratios": {
            "dew": 0.9653,
            "dew_cc": 4.9905,
            "c": 1.0,
            "rust": 0.9431,
            "zig": 0.9008,
            "goose": 3.3103
          }
        },
        {
          "name": "edit_distance",
          "variant": "idiomatic",
          "ns": {
            "dew": 283918,
            "dew_cc": 291014,
            "c": 550418,
            "rust": 544016,
            "zig": 521813,
            "goose": 285919
          },
          "ratios": {
            "dew": 0.5158,
            "dew_cc": 0.5287,
            "c": 1.0,
            "rust": 0.9884,
            "zig": 0.948,
            "goose": 0.5195
          }
        },
        {
          "name": "edit_distance",
          "variant": "optimized",
          "ns": {
            "dew": 13310,
            "dew_cc": 13518,
            "c": 12060,
            "rust": 11817,
            "zig": 12244,
            "goose": 12029
          },
          "ratios": {
            "dew": 1.1036,
            "dew_cc": 1.1209,
            "c": 1.0,
            "rust": 0.9799,
            "zig": 1.0153,
            "goose": 0.9974
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "idiomatic",
          "ns": {
            "dew": 35275563,
            "dew_cc": 36646328,
            "c": 26607741,
            "rust": 28128648,
            "zig": 27657763,
            "goose": 26990860
          },
          "ratios": {
            "dew": 1.3258,
            "dew_cc": 1.3773,
            "c": 1.0,
            "rust": 1.0572,
            "zig": 1.0395,
            "goose": 1.0144
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "optimized",
          "ns": {
            "dew": 1995186,
            "dew_cc": 2691942,
            "c": 1711525,
            "rust": 1703059,
            "zig": 1894106,
            "goose": 1665193
          },
          "ratios": {
            "dew": 1.1657,
            "dew_cc": 1.5728,
            "c": 1.0,
            "rust": 0.9951,
            "zig": 1.1067,
            "goose": 0.9729
          }
        },
        {
          "name": "astar_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 1482010,
            "dew_cc": 1674047,
            "c": 1479173,
            "rust": 1049422,
            "zig": 1642065,
            "goose": 1381615
          },
          "ratios": {
            "dew": 1.0019,
            "dew_cc": 1.1317,
            "c": 1.0,
            "rust": 0.7095,
            "zig": 1.1101,
            "goose": 0.934
          }
        },
        {
          "name": "astar_grid",
          "variant": "optimized",
          "ns": {
            "dew": 1008825,
            "dew_cc": 1563503,
            "c": 893192,
            "rust": 855120,
            "zig": 834138,
            "goose": 914981
          },
          "ratios": {
            "dew": 1.1295,
            "dew_cc": 1.7505,
            "c": 1.0,
            "rust": 0.9574,
            "zig": 0.9339,
            "goose": 1.0244
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8054,
          "dew_cc": 1.3876,
          "c": 1.0,
          "rust": 0.9536,
          "zig": 1.0166,
          "goose": 1.0402
        },
        "idiomatic": {
          "dew": 0.5961,
          "dew_cc": 0.9719,
          "c": 1.0,
          "rust": 0.9388,
          "zig": 1.048,
          "goose": 0.8034
        },
        "optimized": {
          "dew": 1.0883,
          "dew_cc": 1.981,
          "c": 1.0,
          "rust": 0.9686,
          "zig": 0.986,
          "goose": 1.3469
        }
      },
      "buildMs": {
        "dew": 13.5,
        "dew_cc": 25.2,
        "c": 329.9,
        "rust": 1951.5,
        "zig": 621.6,
        "goose": 394.5
      },
      "binKiB": {
        "dew": 194.3,
        "dew_cc": 111.9,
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
            "dew": 2636614,
            "dew_cc": 2626283,
            "c": 2369022,
            "rust": 2492286,
            "zig": 2293055,
            "goose": 2313794
          },
          "ratios": {
            "dew": 1.113,
            "dew_cc": 1.1086,
            "c": 1.0,
            "rust": 1.052,
            "zig": 0.9679,
            "goose": 0.9767
          }
        },
        {
          "name": "huffman_codec",
          "variant": "optimized",
          "ns": {
            "dew": 385652,
            "dew_cc": 504211,
            "c": 380449,
            "rust": 425823,
            "zig": 412537,
            "goose": 451964
          },
          "ratios": {
            "dew": 1.0137,
            "dew_cc": 1.3253,
            "c": 1.0,
            "rust": 1.1193,
            "zig": 1.0843,
            "goose": 1.188
          }
        },
        {
          "name": "hex_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 3477504,
            "dew_cc": 5244316,
            "c": 3215597,
            "rust": 3600440,
            "zig": 3504058,
            "goose": 3375588
          },
          "ratios": {
            "dew": 1.0814,
            "dew_cc": 1.6309,
            "c": 1.0,
            "rust": 1.1197,
            "zig": 1.0897,
            "goose": 1.0498
          }
        },
        {
          "name": "hex_codec",
          "variant": "optimized",
          "ns": {
            "dew": 176715,
            "dew_cc": 664288,
            "c": 391089,
            "rust": 409525,
            "zig": 454280,
            "goose": 432138
          },
          "ratios": {
            "dew": 0.4519,
            "dew_cc": 1.6986,
            "c": 1.0,
            "rust": 1.0471,
            "zig": 1.1616,
            "goose": 1.105
          }
        },
        {
          "name": "glob_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 37819411,
            "dew_cc": 79281255,
            "c": 81246157,
            "rust": 115673977,
            "zig": 66511428,
            "goose": 84976673
          },
          "ratios": {
            "dew": 0.4655,
            "dew_cc": 0.9758,
            "c": 1.0,
            "rust": 1.4237,
            "zig": 0.8186,
            "goose": 1.0459
          }
        },
        {
          "name": "glob_match",
          "variant": "optimized",
          "ns": {
            "dew": 1383397,
            "dew_cc": 1501902,
            "c": 1506769,
            "rust": 1130906,
            "zig": 1364816,
            "goose": 1260143
          },
          "ratios": {
            "dew": 0.9181,
            "dew_cc": 0.9968,
            "c": 1.0,
            "rust": 0.7506,
            "zig": 0.9058,
            "goose": 0.8363
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 5291610,
            "dew_cc": 4700419,
            "c": 3062868,
            "rust": 3388272,
            "zig": 3370556,
            "goose": 4918893
          },
          "ratios": {
            "dew": 1.7277,
            "dew_cc": 1.5346,
            "c": 1.0,
            "rust": 1.1062,
            "zig": 1.1005,
            "goose": 1.606
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "optimized",
          "ns": {
            "dew": 105518,
            "dew_cc": 126137,
            "c": 105532,
            "rust": 112009,
            "zig": 106778,
            "goose": 106364
          },
          "ratios": {
            "dew": 0.9999,
            "dew_cc": 1.1952,
            "c": 1.0,
            "rust": 1.0614,
            "zig": 1.0118,
            "goose": 1.0079
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8937,
          "dew_cc": 1.2812,
          "c": 1.0,
          "rust": 1.0711,
          "zig": 1.0116,
          "goose": 1.0839
        },
        "idiomatic": {
          "dew": 0.9919,
          "dew_cc": 1.2828,
          "c": 1.0,
          "rust": 1.1671,
          "zig": 0.9873,
          "goose": 1.1456
        },
        "optimized": {
          "dew": 0.8053,
          "dew_cc": 1.2797,
          "c": 1.0,
          "rust": 0.983,
          "zig": 1.0365,
          "goose": 1.0256
        }
      },
      "buildMs": {
        "dew": 14.1,
        "dew_cc": 22.8,
        "c": 262.4,
        "rust": 2041.9,
        "zig": 776.9,
        "goose": 599.7
      },
      "binKiB": {
        "dew": 218.3,
        "dew_cc": 116.2,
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
            "dew": 1539477,
            "dew_cc": 3512718,
            "c": 3377807,
            "rust": 1456401,
            "zig": 3323683,
            "goose": 1707448
          },
          "ratios": {
            "dew": 0.4558,
            "dew_cc": 1.0399,
            "c": 1.0,
            "rust": 0.4312,
            "zig": 0.984,
            "goose": 0.5055
          }
        },
        {
          "name": "convex_hull",
          "variant": "optimized",
          "ns": {
            "dew": 52485,
            "dew_cc": 261300,
            "c": 209647,
            "rust": 207178,
            "zig": 239079,
            "goose": 229204
          },
          "ratios": {
            "dew": 0.2503,
            "dew_cc": 1.2464,
            "c": 1.0,
            "rust": 0.9882,
            "zig": 1.1404,
            "goose": 1.0933
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "idiomatic",
          "ns": {
            "dew": 297124,
            "dew_cc": 1910881,
            "c": 1575388,
            "rust": 2178141,
            "zig": 1800008,
            "goose": 1889612
          },
          "ratios": {
            "dew": 0.1886,
            "dew_cc": 1.213,
            "c": 1.0,
            "rust": 1.3826,
            "zig": 1.1426,
            "goose": 1.1995
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "optimized",
          "ns": {
            "dew": 17542,
            "dew_cc": 25207,
            "c": 19677,
            "rust": 20665,
            "zig": 19747,
            "goose": 20199
          },
          "ratios": {
            "dew": 0.8915,
            "dew_cc": 1.281,
            "c": 1.0,
            "rust": 1.0502,
            "zig": 1.0036,
            "goose": 1.0265
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "idiomatic",
          "ns": {
            "dew": 36913820,
            "dew_cc": 31926722,
            "c": 29739745,
            "rust": 33804751,
            "zig": 29270403,
            "goose": 27809609
          },
          "ratios": {
            "dew": 1.2412,
            "dew_cc": 1.0735,
            "c": 1.0,
            "rust": 1.1367,
            "zig": 0.9842,
            "goose": 0.9351
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "optimized",
          "ns": {
            "dew": 1494368,
            "dew_cc": 1441022,
            "c": 1527206,
            "rust": 1466980,
            "zig": 1551317,
            "goose": 1463455
          },
          "ratios": {
            "dew": 0.9785,
            "dew_cc": 0.9436,
            "c": 1.0,
            "rust": 0.9606,
            "zig": 1.0158,
            "goose": 0.9583
          }
        },
        {
          "name": "triangle_raster",
          "variant": "idiomatic",
          "ns": {
            "dew": 2029941,
            "dew_cc": 1793341,
            "c": 1001696,
            "rust": 1645856,
            "zig": 1711836,
            "goose": 1585059
          },
          "ratios": {
            "dew": 2.0265,
            "dew_cc": 1.7903,
            "c": 1.0,
            "rust": 1.6431,
            "zig": 1.7089,
            "goose": 1.5824
          }
        },
        {
          "name": "triangle_raster",
          "variant": "optimized",
          "ns": {
            "dew": 342034,
            "dew_cc": 2018246,
            "c": 316479,
            "rust": 313880,
            "zig": 302679,
            "goose": 849882
          },
          "ratios": {
            "dew": 1.0807,
            "dew_cc": 6.3772,
            "c": 1.0,
            "rust": 0.9918,
            "zig": 0.9564,
            "goose": 2.6854
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6894,
          "dew_cc": 1.4822,
          "c": 1.0,
          "rust": 1.0121,
          "zig": 1.0973,
          "goose": 1.1264
        },
        "idiomatic": {
          "dew": 0.6819,
          "dew_cc": 1.2478,
          "c": 1.0,
          "rust": 1.0272,
          "zig": 1.1727,
          "goose": 0.9732
        },
        "optimized": {
          "dew": 0.697,
          "dew_cc": 1.7606,
          "c": 1.0,
          "rust": 0.9972,
          "zig": 1.0269,
          "goose": 1.3036
        }
      },
      "buildMs": {
        "dew": 28.2,
        "dew_cc": 22.9,
        "c": 367.8,
        "rust": 1997.1,
        "zig": 9781.1,
        "goose": 656.9
      },
      "binKiB": {
        "dew": 298.3,
        "dew_cc": 111.7,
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
            "dew": 1098236,
            "dew_cc": 1164690,
            "c": 1000991,
            "rust": 1073758,
            "zig": 1002128,
            "goose": 1073870
          },
          "ratios": {
            "dew": 1.0971,
            "dew_cc": 1.1635,
            "c": 1.0,
            "rust": 1.0727,
            "zig": 1.0011,
            "goose": 1.0728
          }
        },
        {
          "name": "bigint_mul",
          "variant": "optimized",
          "ns": {
            "dew": 300987,
            "dew_cc": 767920,
            "c": 352659,
            "rust": 350163,
            "zig": 313271,
            "goose": 517853
          },
          "ratios": {
            "dew": 0.8535,
            "dew_cc": 2.1775,
            "c": 1.0,
            "rust": 0.9929,
            "zig": 0.8883,
            "goose": 1.4684
          }
        },
        {
          "name": "game_of_life",
          "variant": "idiomatic",
          "ns": {
            "dew": 14568467,
            "dew_cc": 18546639,
            "c": 13316465,
            "rust": 26633450,
            "zig": 17360250,
            "goose": 13192902
          },
          "ratios": {
            "dew": 1.094,
            "dew_cc": 1.3928,
            "c": 1.0,
            "rust": 2.0,
            "zig": 1.3037,
            "goose": 0.9907
          }
        },
        {
          "name": "game_of_life",
          "variant": "optimized",
          "ns": {
            "dew": 55613,
            "dew_cc": 365698,
            "c": 99560,
            "rust": 94177,
            "zig": 95547,
            "goose": 441268
          },
          "ratios": {
            "dew": 0.5586,
            "dew_cc": 3.6731,
            "c": 1.0,
            "rust": 0.9459,
            "zig": 0.9597,
            "goose": 4.4322
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "idiomatic",
          "ns": {
            "dew": 2704943,
            "dew_cc": 2587137,
            "c": 1693993,
            "rust": 2786995,
            "zig": 1879273,
            "goose": 3513525
          },
          "ratios": {
            "dew": 1.5968,
            "dew_cc": 1.5272,
            "c": 1.0,
            "rust": 1.6452,
            "zig": 1.1094,
            "goose": 2.0741
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "optimized",
          "ns": {
            "dew": 574478,
            "dew_cc": 1090209,
            "c": 551842,
            "rust": 556780,
            "zig": 545999,
            "goose": 1203172
          },
          "ratios": {
            "dew": 1.041,
            "dew_cc": 1.9756,
            "c": 1.0,
            "rust": 1.0089,
            "zig": 0.9894,
            "goose": 2.1803
          }
        },
        {
          "name": "bloom_filter",
          "variant": "idiomatic",
          "ns": {
            "dew": 666964,
            "dew_cc": 1608580,
            "c": 1248018,
            "rust": 1287484,
            "zig": 1209341,
            "goose": 1330986
          },
          "ratios": {
            "dew": 0.5344,
            "dew_cc": 1.2889,
            "c": 1.0,
            "rust": 1.0316,
            "zig": 0.969,
            "goose": 1.0665
          }
        },
        {
          "name": "bloom_filter",
          "variant": "optimized",
          "ns": {
            "dew": 647905,
            "dew_cc": 819055,
            "c": 563916,
            "rust": 558960,
            "zig": 675319,
            "goose": 718839
          },
          "ratios": {
            "dew": 1.1489,
            "dew_cc": 1.4524,
            "c": 1.0,
            "rust": 0.9912,
            "zig": 1.1976,
            "goose": 1.2747
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.935,
          "dew_cc": 1.7103,
          "c": 1.0,
          "rust": 1.1662,
          "zig": 1.0446,
          "goose": 1.598
        },
        "idiomatic": {
          "dew": 1.006,
          "dew_cc": 1.3364,
          "c": 1.0,
          "rust": 1.3814,
          "zig": 1.0883,
          "goose": 1.2383
        },
        "optimized": {
          "dew": 0.869,
          "dew_cc": 2.1888,
          "c": 1.0,
          "rust": 0.9845,
          "zig": 1.0025,
          "goose": 2.0623
        }
      },
      "buildMs": {
        "dew": 12.8,
        "dew_cc": 27.0,
        "c": 437.7,
        "rust": 2003.8,
        "zig": 727.7,
        "goose": 401.8
      },
      "binKiB": {
        "dew": 202.3,
        "dew_cc": 115.9,
        "c": 38.0,
        "rust": 1980.6,
        "zig": 1187.2,
        "goose": 99.3
      }
    }
  ]
};

// Generated from build/benchmarks/results_macos_aarch64.json (99 cases, 12 suites, Apple M1 macOS 27.3 arm64).
export const BENCHMARKS_AARCH64: BenchmarkDataset = {
  "cpu": "Apple M1 (macOS 27.3 arm64)",
  "resultsFile": "RESULTS_MACOS_AARCH64.md",
  "totalCases": 99,
  "idiomaticCases": 51,
  "optimizedCases": 48,
  "summary": {
    "all": {
      "dew": 0.9983,
      "dew_cc": 1.2754,
      "c": 1.0,
      "rust": 1.0866,
      "zig": 0.9038,
      "goose": 0.8835
    },
    "idiomatic": {
      "dew": 1.1771,
      "dew_cc": 1.2893,
      "c": 1.0,
      "rust": 1.022,
      "zig": 1.1018,
      "goose": 0.9276
    },
    "optimized": {
      "dew": 0.838,
      "dew_cc": 1.2608,
      "c": 1.0,
      "rust": 1.1598,
      "zig": 0.7322,
      "goose": 0.837
    }
  },
  "buildSummary": {
    "medianCompileMs": {
      "dew": 360.2,
      "dew_cc": 370.1,
      "c": 192.3,
      "rust": 2253.8,
      "zig": 647.2,
      "goose": 531.2
    },
    "medianBinKiB": {
      "dew": 436.2,
      "dew_cc": 469.6,
      "c": 51.8,
      "rust": 450.0,
      "zig": 87.3,
      "goose": 74.5
    },
    "selfHost": [
      {
        "target": "x86_64 rel",
        "time": "1055.2 ms",
        "rss": "22.8 MiB"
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
            "dew": 2495333,
            "dew_cc": 2575000,
            "c": 2384500,
            "rust": 1482583,
            "zig": 2121750,
            "goose": 2460000
          },
          "ratios": {
            "dew": 1.0465,
            "dew_cc": 1.0799,
            "c": 1.0,
            "rust": 0.6218,
            "zig": 0.8898,
            "goose": 1.0317
          }
        },
        {
          "name": "nbody",
          "variant": "optimized",
          "ns": {
            "dew": 2317833,
            "dew_cc": 2574800,
            "c": 2362000,
            "rust": 1482345,
            "zig": 1273636,
            "goose": 1229166
          },
          "ratios": {
            "dew": 0.9813,
            "dew_cc": 1.0901,
            "c": 1.0,
            "rust": 0.6276,
            "zig": 0.5392,
            "goose": 0.5204
          }
        },
        {
          "name": "mandelbrot",
          "variant": "idiomatic",
          "ns": {
            "dew": 13054000,
            "dew_cc": 13051000,
            "c": 12983000,
            "rust": 13774500,
            "zig": 13797000,
            "goose": 13789000
          },
          "ratios": {
            "dew": 1.0055,
            "dew_cc": 1.0052,
            "c": 1.0,
            "rust": 1.061,
            "zig": 1.0627,
            "goose": 1.0621
          }
        },
        {
          "name": "mandelbrot",
          "variant": "optimized",
          "ns": {
            "dew": 772777,
            "dew_cc": 1146000,
            "c": 1005230,
            "rust": 1076429,
            "zig": 549153,
            "goose": 584625
          },
          "ratios": {
            "dew": 0.7688,
            "dew_cc": 1.14,
            "c": 1.0,
            "rust": 1.0708,
            "zig": 0.5463,
            "goose": 0.5816
          }
        },
        {
          "name": "matmul",
          "variant": "idiomatic",
          "ns": {
            "dew": 1458100,
            "dew_cc": 785388,
            "c": 1560666,
            "rust": 1247621,
            "zig": 1252272,
            "goose": 1151583
          },
          "ratios": {
            "dew": 0.9343,
            "dew_cc": 0.5032,
            "c": 1.0,
            "rust": 0.7994,
            "zig": 0.8024,
            "goose": 0.7379
          }
        },
        {
          "name": "matmul",
          "variant": "optimized",
          "ns": {
            "dew": 331285,
            "dew_cc": 785333,
            "c": 1560666,
            "rust": 1247962,
            "zig": 103035,
            "goose": 175841
          },
          "ratios": {
            "dew": 0.2123,
            "dew_cc": 0.5032,
            "c": 1.0,
            "rust": 0.7996,
            "zig": 0.066,
            "goose": 0.1127
          }
        },
        {
          "name": "spectral_norm",
          "variant": "idiomatic",
          "ns": {
            "dew": 7088000,
            "dew_cc": 7612000,
            "c": 7216000,
            "rust": 5486750,
            "zig": 5425500,
            "goose": 5532000
          },
          "ratios": {
            "dew": 0.9823,
            "dew_cc": 1.0549,
            "c": 1.0,
            "rust": 0.7604,
            "zig": 0.7519,
            "goose": 0.7666
          }
        },
        {
          "name": "spectral_norm",
          "variant": "optimized",
          "ns": {
            "dew": 2345000,
            "dew_cc": 7613000,
            "c": 7217500,
            "rust": 5487104,
            "zig": 1303909,
            "goose": 1346200
          },
          "ratios": {
            "dew": 0.3249,
            "dew_cc": 1.0548,
            "c": 1.0,
            "rust": 0.7602,
            "zig": 0.1807,
            "goose": 0.1865
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "idiomatic",
          "ns": {
            "dew": 472633,
            "dew_cc": 571920,
            "c": 483344,
            "rust": 567033,
            "zig": 566040,
            "goose": 629956
          },
          "ratios": {
            "dew": 0.9778,
            "dew_cc": 1.1833,
            "c": 1.0,
            "rust": 1.1731,
            "zig": 1.1711,
            "goose": 1.3033
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "optimized",
          "ns": {
            "dew": 472333,
            "dew_cc": 571960,
            "c": 483200,
            "rust": 567201,
            "zig": 186194,
            "goose": 248018
          },
          "ratios": {
            "dew": 0.9775,
            "dew_cc": 1.1837,
            "c": 1.0,
            "rust": 1.1738,
            "zig": 0.3853,
            "goose": 0.5133
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7381,
          "dew_cc": 0.9389,
          "c": 1.0,
          "rust": 0.8617,
          "zig": 0.4962,
          "goose": 0.5522
        },
        "idiomatic": {
          "dew": 0.9886,
          "dew_cc": 0.9263,
          "c": 1.0,
          "rust": 0.86,
          "zig": 0.9225,
          "goose": 0.9582
        },
        "optimized": {
          "dew": 0.5512,
          "dew_cc": 0.9517,
          "c": 1.0,
          "rust": 0.8633,
          "zig": 0.2669,
          "goose": 0.3182
        }
      },
      "buildMs": {
        "dew": 573.6,
        "dew_cc": 387.5,
        "c": 142.9,
        "rust": 2806.1,
        "zig": 615.8,
        "goose": 1422.1
      },
      "binKiB": {
        "dew": 436.1,
        "dew_cc": 536.4,
        "c": 50.1,
        "rust": 449.6,
        "zig": 85.6,
        "goose": 74.7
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
            "dew": 1913000,
            "dew_cc": 1679200,
            "c": 1033666,
            "rust": 1180226,
            "zig": 1255285,
            "goose": 833727
          },
          "ratios": {
            "dew": 1.8507,
            "dew_cc": 1.6245,
            "c": 1.0,
            "rust": 1.1418,
            "zig": 1.2144,
            "goose": 0.8066
          }
        },
        {
          "name": "sieve",
          "variant": "optimized",
          "ns": {
            "dew": 582560,
            "dew_cc": 487724,
            "c": 227440,
            "rust": 1179329,
            "zig": 315604,
            "goose": 470200
          },
          "ratios": {
            "dew": 2.5614,
            "dew_cc": 2.1444,
            "c": 1.0,
            "rust": 5.1852,
            "zig": 1.3876,
            "goose": 2.0674
          }
        },
        {
          "name": "sha256",
          "variant": "idiomatic",
          "ns": {
            "dew": 1086230,
            "dew_cc": 1304090,
            "c": 1194916,
            "rust": 1217927,
            "zig": 1168500,
            "goose": 1247300
          },
          "ratios": {
            "dew": 0.909,
            "dew_cc": 1.0914,
            "c": 1.0,
            "rust": 1.0193,
            "zig": 0.9779,
            "goose": 1.0438
          }
        },
        {
          "name": "sha256",
          "variant": "optimized",
          "ns": {
            "dew": 1039500,
            "dew_cc": 1236090,
            "c": 734400,
            "rust": 1261125,
            "zig": 765157,
            "goose": 764368
          },
          "ratios": {
            "dew": 1.4154,
            "dew_cc": 1.6831,
            "c": 1.0,
            "rust": 1.7172,
            "zig": 1.0419,
            "goose": 1.0408
          }
        },
        {
          "name": "chacha20",
          "variant": "idiomatic",
          "ns": {
            "dew": 1989000,
            "dew_cc": 1931285,
            "c": 1591777,
            "rust": 1591476,
            "zig": 1591777,
            "goose": 1591333
          },
          "ratios": {
            "dew": 1.2495,
            "dew_cc": 1.2133,
            "c": 1.0,
            "rust": 0.9998,
            "zig": 1.0,
            "goose": 0.9997
          }
        },
        {
          "name": "chacha20",
          "variant": "optimized",
          "ns": {
            "dew": 1844125,
            "dew_cc": 1932142,
            "c": 1591666,
            "rust": 1591722,
            "zig": 504413,
            "goose": 621652
          },
          "ratios": {
            "dew": 1.1586,
            "dew_cc": 1.2139,
            "c": 1.0,
            "rust": 1.0,
            "zig": 0.3169,
            "goose": 0.3906
          }
        },
        {
          "name": "fft",
          "variant": "idiomatic",
          "ns": {
            "dew": 162741,
            "dew_cc": 174465,
            "c": 136103,
            "rust": 147418,
            "zig": 144472,
            "goose": 146677
          },
          "ratios": {
            "dew": 1.1957,
            "dew_cc": 1.2819,
            "c": 1.0,
            "rust": 1.0831,
            "zig": 1.0615,
            "goose": 1.0777
          }
        },
        {
          "name": "fft",
          "variant": "optimized",
          "ns": {
            "dew": 73288,
            "dew_cc": 97333,
            "c": 77705,
            "rust": 147519,
            "zig": 57865,
            "goose": 80894
          },
          "ratios": {
            "dew": 0.9432,
            "dew_cc": 1.2526,
            "c": 1.0,
            "rust": 1.8984,
            "zig": 0.7447,
            "goose": 1.041
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.3328,
          "dew_cc": 1.4044,
          "c": 1.0,
          "rust": 1.4657,
          "zig": 0.8999,
          "goose": 0.9715
        },
        "idiomatic": {
          "dew": 1.2591,
          "dew_cc": 1.2886,
          "c": 1.0,
          "rust": 1.0595,
          "zig": 1.0596,
          "goose": 0.9759
        },
        "optimized": {
          "dew": 1.4108,
          "dew_cc": 1.5306,
          "c": 1.0,
          "rust": 2.0277,
          "zig": 0.7643,
          "goose": 0.9671
        }
      },
      "buildMs": {
        "dew": 347.5,
        "dew_cc": 398.1,
        "c": 250.5,
        "rust": 2193.4,
        "zig": 595.8,
        "goose": 524.1
      },
      "binKiB": {
        "dew": 419.8,
        "dew_cc": 536.3,
        "c": 66.4,
        "rust": 433.6,
        "zig": 86.7,
        "goose": 74.3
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
            "dew": 156614,
            "dew_cc": 171985,
            "c": 149180,
            "rust": 88297,
            "zig": 83952,
            "goose": 201100
          },
          "ratios": {
            "dew": 1.0498,
            "dew_cc": 1.1529,
            "c": 1.0,
            "rust": 0.5919,
            "zig": 0.5628,
            "goose": 1.348
          }
        },
        {
          "name": "json_parse",
          "variant": "optimized",
          "ns": {
            "dew": 142770,
            "dew_cc": 172129,
            "c": 149134,
            "rust": 88300,
            "zig": 71911,
            "goose": 67592
          },
          "ratios": {
            "dew": 0.9573,
            "dew_cc": 1.1542,
            "c": 1.0,
            "rust": 0.5921,
            "zig": 0.4822,
            "goose": 0.4532
          }
        },
        {
          "name": "csv_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 725550,
            "dew_cc": 515178,
            "c": 456656,
            "rust": 628628,
            "zig": 505857,
            "goose": 592958
          },
          "ratios": {
            "dew": 1.5888,
            "dew_cc": 1.1282,
            "c": 1.0,
            "rust": 1.3766,
            "zig": 1.1077,
            "goose": 1.2985
          }
        },
        {
          "name": "csv_parse",
          "variant": "optimized",
          "ns": {
            "dew": 629636,
            "dew_cc": 515428,
            "c": 456531,
            "rust": 628635,
            "zig": 439484,
            "goose": 472774
          },
          "ratios": {
            "dew": 1.3792,
            "dew_cc": 1.129,
            "c": 1.0,
            "rust": 1.377,
            "zig": 0.9627,
            "goose": 1.0356
          }
        },
        {
          "name": "base64",
          "variant": "idiomatic",
          "ns": {
            "dew": 301857,
            "dew_cc": 347666,
            "c": 266469,
            "rust": 329240,
            "zig": 279933,
            "goose": 305369
          },
          "ratios": {
            "dew": 1.1328,
            "dew_cc": 1.3047,
            "c": 1.0,
            "rust": 1.2356,
            "zig": 1.0505,
            "goose": 1.146
          }
        },
        {
          "name": "base64",
          "variant": "optimized",
          "ns": {
            "dew": 240862,
            "dew_cc": 277807,
            "c": 235721,
            "rust": 237991,
            "zig": 247781,
            "goose": 247561
          },
          "ratios": {
            "dew": 1.0218,
            "dew_cc": 1.1785,
            "c": 1.0,
            "rust": 1.0096,
            "zig": 1.0512,
            "goose": 1.0502
          }
        },
        {
          "name": "lz_compress",
          "variant": "idiomatic",
          "ns": {
            "dew": 374552,
            "dew_cc": 378828,
            "c": 302000,
            "rust": 330305,
            "zig": 303571,
            "goose": 346657
          },
          "ratios": {
            "dew": 1.2402,
            "dew_cc": 1.2544,
            "c": 1.0,
            "rust": 1.0937,
            "zig": 1.0052,
            "goose": 1.1479
          }
        },
        {
          "name": "lz_compress",
          "variant": "optimized",
          "ns": {
            "dew": 320279,
            "dew_cc": 270433,
            "c": 243879,
            "rust": 249879,
            "zig": 245465,
            "goose": 301891
          },
          "ratios": {
            "dew": 1.3133,
            "dew_cc": 1.1089,
            "c": 1.0,
            "rust": 1.0246,
            "zig": 1.0065,
            "goose": 1.2379
          }
        },
        {
          "name": "expr_eval",
          "variant": "idiomatic",
          "ns": {
            "dew": 571920,
            "dew_cc": 849941,
            "c": 496068,
            "rust": 458170,
            "zig": 442781,
            "goose": 405200
          },
          "ratios": {
            "dew": 1.1529,
            "dew_cc": 1.7134,
            "c": 1.0,
            "rust": 0.9236,
            "zig": 0.8926,
            "goose": 0.8168
          }
        },
        {
          "name": "expr_eval",
          "variant": "optimized",
          "ns": {
            "dew": 455625,
            "dew_cc": 503137,
            "c": 375743,
            "rust": 409224,
            "zig": 379447,
            "goose": 414714
          },
          "ratios": {
            "dew": 1.2126,
            "dew_cc": 1.339,
            "c": 1.0,
            "rust": 1.0891,
            "zig": 1.0099,
            "goose": 1.1037
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.1923,
          "dew_cc": 1.2359,
          "c": 1.0,
          "rust": 0.9932,
          "zig": 0.884,
          "goose": 1.0239
        },
        "idiomatic": {
          "dew": 1.2199,
          "dew_cc": 1.2954,
          "c": 1.0,
          "rust": 1.0034,
          "zig": 0.8991,
          "goose": 1.1347
        },
        "optimized": {
          "dew": 1.1653,
          "dew_cc": 1.1792,
          "c": 1.0,
          "rust": 0.9832,
          "zig": 0.8691,
          "goose": 0.924
        }
      },
      "buildMs": {
        "dew": 358.5,
        "dew_cc": 369.6,
        "c": 195.5,
        "rust": 2334.8,
        "zig": 1443.3,
        "goose": 503.2
      },
      "binKiB": {
        "dew": 436.4,
        "dew_cc": 477.3,
        "c": 67.3,
        "rust": 451.8,
        "zig": 119.8,
        "goose": 91.3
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
            "dew": 1137250,
            "dew_cc": 4788500,
            "c": 4393000,
            "rust": 1015254,
            "zig": 2744333,
            "goose": 1430571
          },
          "ratios": {
            "dew": 0.2589,
            "dew_cc": 1.09,
            "c": 1.0,
            "rust": 0.2311,
            "zig": 0.6247,
            "goose": 0.3256
          }
        },
        {
          "name": "sort_u64",
          "variant": "optimized",
          "ns": {
            "dew": 822294,
            "dew_cc": 700950,
            "c": 555000,
            "rust": 505704,
            "zig": 565363,
            "goose": 546320
          },
          "ratios": {
            "dew": 1.4816,
            "dew_cc": 1.263,
            "c": 1.0,
            "rust": 0.9112,
            "zig": 1.0187,
            "goose": 0.9844
          }
        },
        {
          "name": "sort_u32",
          "variant": "idiomatic",
          "ns": {
            "dew": 1111416,
            "dew_cc": 4859000,
            "c": 4396666,
            "rust": 965984,
            "zig": 2596000,
            "goose": 1398600
          },
          "ratios": {
            "dew": 0.2528,
            "dew_cc": 1.1052,
            "c": 1.0,
            "rust": 0.2197,
            "zig": 0.5904,
            "goose": 0.3181
          }
        },
        {
          "name": "sort_u32",
          "variant": "optimized",
          "ns": {
            "dew": 761631,
            "dew_cc": 352916,
            "c": 368888,
            "rust": 306325,
            "zig": 368742,
            "goose": 334714
          },
          "ratios": {
            "dew": 2.0647,
            "dew_cc": 0.9567,
            "c": 1.0,
            "rust": 0.8304,
            "zig": 0.9996,
            "goose": 0.9074
          }
        },
        {
          "name": "binary_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 8251000,
            "dew_cc": 8980000,
            "c": 7855000,
            "rust": 7755125,
            "zig": 7882000,
            "goose": 7800000
          },
          "ratios": {
            "dew": 1.0504,
            "dew_cc": 1.1432,
            "c": 1.0,
            "rust": 0.9873,
            "zig": 1.0034,
            "goose": 0.993
          }
        },
        {
          "name": "binary_search",
          "variant": "optimized",
          "ns": {
            "dew": 862312,
            "dew_cc": 1609000,
            "c": 1597333,
            "rust": 1574773,
            "zig": 1574777,
            "goose": 1472000
          },
          "ratios": {
            "dew": 0.5398,
            "dew_cc": 1.0073,
            "c": 1.0,
            "rust": 0.9859,
            "zig": 0.9859,
            "goose": 0.9215
          }
        },
        {
          "name": "string_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 2496200,
            "dew_cc": 2493800,
            "c": 3305750,
            "rust": 4446236,
            "zig": 4870000,
            "goose": 3551750
          },
          "ratios": {
            "dew": 0.7551,
            "dew_cc": 0.7544,
            "c": 1.0,
            "rust": 1.345,
            "zig": 1.4732,
            "goose": 1.0744
          }
        },
        {
          "name": "string_search",
          "variant": "optimized",
          "ns": {
            "dew": 1382400,
            "dew_cc": 2493666,
            "c": 3324500,
            "rust": 4449305,
            "zig": 1193666,
            "goose": 6352000
          },
          "ratios": {
            "dew": 0.4158,
            "dew_cc": 0.7501,
            "c": 1.0,
            "rust": 1.3383,
            "zig": 0.3591,
            "goose": 1.9107
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6592,
          "dew_cc": 0.9934,
          "c": 1.0,
          "rust": 0.7137,
          "zig": 0.816,
          "goose": 0.8035
        },
        "idiomatic": {
          "dew": 0.4773,
          "dew_cc": 1.0096,
          "c": 1.0,
          "rust": 0.5096,
          "zig": 0.8593,
          "goose": 0.5766
        },
        "optimized": {
          "dew": 0.9103,
          "dew_cc": 0.9775,
          "c": 1.0,
          "rust": 0.9996,
          "zig": 0.7748,
          "goose": 1.1198
        }
      },
      "buildMs": {
        "dew": 419.8,
        "dew_cc": 363.4,
        "c": 146.4,
        "rust": 2271.2,
        "zig": 889.0,
        "goose": 472.7
      },
      "binKiB": {
        "dew": 550.6,
        "dew_cc": 461.1,
        "c": 51.1,
        "rust": 453.3,
        "zig": 87.7,
        "goose": 75.4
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
            "dew": 840300,
            "dew_cc": 1020750,
            "c": 616928,
            "rust": 776427,
            "zig": 647142,
            "goose": 745000
          },
          "ratios": {
            "dew": 1.3621,
            "dew_cc": 1.6546,
            "c": 1.0,
            "rust": 1.2585,
            "zig": 1.049,
            "goose": 1.2076
          }
        },
        {
          "name": "dijkstra",
          "variant": "optimized",
          "ns": {
            "dew": 269333,
            "dew_cc": 963333,
            "c": 419593,
            "rust": 421193,
            "zig": 414062,
            "goose": 443548
          },
          "ratios": {
            "dew": 0.6419,
            "dew_cc": 2.2959,
            "c": 1.0,
            "rust": 1.0038,
            "zig": 0.9868,
            "goose": 1.0571
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "idiomatic",
          "ns": {
            "dew": 947333,
            "dew_cc": 3050000,
            "c": 2659600,
            "rust": 740150,
            "zig": 1779000,
            "goose": 994714
          },
          "ratios": {
            "dew": 0.3562,
            "dew_cc": 1.1468,
            "c": 1.0,
            "rust": 0.2783,
            "zig": 0.6689,
            "goose": 0.374
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "optimized",
          "ns": {
            "dew": 314886,
            "dew_cc": 322578,
            "c": 245369,
            "rust": 223965,
            "zig": 249800,
            "goose": 262060
          },
          "ratios": {
            "dew": 1.2833,
            "dew_cc": 1.3147,
            "c": 1.0,
            "rust": 0.9128,
            "zig": 1.0181,
            "goose": 1.068
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "idiomatic",
          "ns": {
            "dew": 631380,
            "dew_cc": 648631,
            "c": 407035,
            "rust": 486969,
            "zig": 462217,
            "goose": 451000
          },
          "ratios": {
            "dew": 1.5512,
            "dew_cc": 1.5936,
            "c": 1.0,
            "rust": 1.1964,
            "zig": 1.1356,
            "goose": 1.108
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "optimized",
          "ns": {
            "dew": 351323,
            "dew_cc": 524192,
            "c": 320842,
            "rust": 337764,
            "zig": 361459,
            "goose": 365228
          },
          "ratios": {
            "dew": 1.095,
            "dew_cc": 1.6338,
            "c": 1.0,
            "rust": 1.0527,
            "zig": 1.1266,
            "goose": 1.1383
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9375,
          "dew_cc": 1.5689,
          "c": 1.0,
          "rust": 0.8599,
          "zig": 0.9829,
          "goose": 0.9291
        },
        "idiomatic": {
          "dew": 0.9096,
          "dew_cc": 1.446,
          "c": 1.0,
          "rust": 0.7483,
          "zig": 0.9271,
          "goose": 0.7939
        },
        "optimized": {
          "dew": 0.9662,
          "dew_cc": 1.7021,
          "c": 1.0,
          "rust": 0.988,
          "zig": 1.0421,
          "goose": 1.0872
        }
      },
      "buildMs": {
        "dew": 375.6,
        "dew_cc": 366.7,
        "c": 165.0,
        "rust": 2150.4,
        "zig": 699.2,
        "goose": 554.8
      },
      "binKiB": {
        "dew": 485.0,
        "dew_cc": 460.8,
        "c": 50.9,
        "rust": 435.6,
        "zig": 118.7,
        "goose": 74.3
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
            "dew": 5228000,
            "dew_cc": 2741666,
            "c": 2188750,
            "rust": 1613025,
            "zig": 4638000,
            "goose": 2570000
          },
          "ratios": {
            "dew": 2.3886,
            "dew_cc": 1.2526,
            "c": 1.0,
            "rust": 0.737,
            "zig": 2.119,
            "goose": 1.1742
          }
        },
        {
          "name": "hashmap_u64",
          "variant": "optimized",
          "ns": {
            "dew": 2551400,
            "dew_cc": 1363888,
            "c": 1191300,
            "rust": 1130715,
            "zig": 1200727,
            "goose": 1128750
          },
          "ratios": {
            "dew": 2.1417,
            "dew_cc": 1.1449,
            "c": 1.0,
            "rust": 0.9491,
            "zig": 1.0079,
            "goose": 0.9475
          }
        },
        {
          "name": "hashmap_str",
          "variant": "idiomatic",
          "ns": {
            "dew": 2662000,
            "dew_cc": 988357,
            "c": 412718,
            "rust": 2200257,
            "zig": 422030,
            "goose": 300200
          },
          "ratios": {
            "dew": 6.4499,
            "dew_cc": 2.3948,
            "c": 1.0,
            "rust": 5.3311,
            "zig": 1.0226,
            "goose": 0.7274
          }
        },
        {
          "name": "hashmap_str",
          "variant": "optimized",
          "ns": {
            "dew": 173146,
            "dew_cc": 219050,
            "c": 194104,
            "rust": 187476,
            "zig": 177736,
            "goose": 201454
          },
          "ratios": {
            "dew": 0.892,
            "dew_cc": 1.1285,
            "c": 1.0,
            "rust": 0.9659,
            "zig": 0.9157,
            "goose": 1.0379
          }
        },
        {
          "name": "btree_ordered",
          "variant": "stdlib",
          "ns": {
            "dew": 5888000,
            "dew_cc": 5643500,
            "c": 4231666,
            "rust": 4421653,
            "zig": 4611500,
            "goose": 4508000
          },
          "ratios": {
            "dew": 1.3914,
            "dew_cc": 1.3336,
            "c": 1.0,
            "rust": 1.0449,
            "zig": 1.0898,
            "goose": 1.0653
          }
        },
        {
          "name": "bitset_ops",
          "variant": "idiomatic",
          "ns": {
            "dew": 3987666,
            "dew_cc": 4616666,
            "c": 2099571,
            "rust": 1605166,
            "zig": 3089000,
            "goose": 2102285
          },
          "ratios": {
            "dew": 1.8993,
            "dew_cc": 2.1989,
            "c": 1.0,
            "rust": 0.7645,
            "zig": 1.4713,
            "goose": 1.0013
          }
        },
        {
          "name": "bitset_ops",
          "variant": "optimized",
          "ns": {
            "dew": 6616,
            "dew_cc": 756722,
            "c": 659800,
            "rust": 1618338,
            "zig": 631523,
            "goose": 647809
          },
          "ratios": {
            "dew": 0.01,
            "dew_cc": 1.1469,
            "c": 1.0,
            "rust": 2.4528,
            "zig": 0.9571,
            "goose": 0.9818
          }
        },
        {
          "name": "lru_cache",
          "variant": "stdlib",
          "ns": {
            "dew": 3176000,
            "dew_cc": 887266,
            "c": 526480,
            "rust": 812431,
            "zig": 2908600,
            "goose": 889071
          },
          "ratios": {
            "dew": 6.0325,
            "dew_cc": 1.6853,
            "c": 1.0,
            "rust": 1.5431,
            "zig": 5.5246,
            "goose": 1.6887
          }
        },
        {
          "name": "fenwick_tree",
          "variant": "stdlib",
          "ns": {
            "dew": 2963500,
            "dew_cc": 3406750,
            "c": 2415200,
            "rust": 2400991,
            "zig": 2439200,
            "goose": 2457333
          },
          "ratios": {
            "dew": 1.227,
            "dew_cc": 1.4105,
            "c": 1.0,
            "rust": 0.9941,
            "zig": 1.0099,
            "goose": 1.0174
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.2151,
          "dew_cc": 1.4645,
          "c": 1.0,
          "rust": 1.303,
          "zig": 1.3711,
          "goose": 1.047
        },
        "idiomatic": {
          "dew": 2.5893,
          "dew_cc": 1.6598,
          "c": 1.0,
          "rust": 1.2995,
          "zig": 1.639,
          "goose": 1.0775
        },
        "optimized": {
          "dew": 0.2676,
          "dew_cc": 1.1401,
          "c": 1.0,
          "rust": 1.3101,
          "zig": 0.9595,
          "goose": 0.9884
        }
      },
      "buildMs": {
        "dew": 364.5,
        "dew_cc": 374.2,
        "c": 258.0,
        "rust": 2638.2,
        "zig": 911.5,
        "goose": 526.0
      },
      "binKiB": {
        "dew": 452.9,
        "dew_cc": 477.4,
        "c": 67.5,
        "rust": 470.8,
        "zig": 88.7,
        "goose": 91.1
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
            "dew": 210052,
            "dew_cc": 211837,
            "c": 135463,
            "rust": 482384,
            "zig": 304774,
            "goose": 138656
          },
          "ratios": {
            "dew": 1.5506,
            "dew_cc": 1.5638,
            "c": 1.0,
            "rust": 3.561,
            "zig": 2.2499,
            "goose": 1.0236
          }
        },
        {
          "name": "lu_solve",
          "variant": "optimized",
          "ns": {
            "dew": 245033,
            "dew_cc": 178000,
            "c": 190957,
            "rust": 482400,
            "zig": 126884,
            "goose": 131166
          },
          "ratios": {
            "dew": 1.2832,
            "dew_cc": 0.9321,
            "c": 1.0,
            "rust": 2.5262,
            "zig": 0.6645,
            "goose": 0.6869
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "idiomatic",
          "ns": {
            "dew": 286538,
            "dew_cc": 296902,
            "c": 263625,
            "rust": 255425,
            "zig": 785611,
            "goose": 271833
          },
          "ratios": {
            "dew": 1.0869,
            "dew_cc": 1.1262,
            "c": 1.0,
            "rust": 0.9689,
            "zig": 2.98,
            "goose": 1.0311
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "optimized",
          "ns": {
            "dew": 514500,
            "dew_cc": 230075,
            "c": 169864,
            "rust": 259184,
            "zig": 188446,
            "goose": 177986
          },
          "ratios": {
            "dew": 3.0289,
            "dew_cc": 1.3545,
            "c": 1.0,
            "rust": 1.5258,
            "zig": 1.1094,
            "goose": 1.0478
          }
        },
        {
          "name": "prefix_hist",
          "variant": "idiomatic",
          "ns": {
            "dew": 379500,
            "dew_cc": 404371,
            "c": 483147,
            "rust": 248976,
            "zig": 614454,
            "goose": 499476
          },
          "ratios": {
            "dew": 0.7855,
            "dew_cc": 0.837,
            "c": 1.0,
            "rust": 0.5153,
            "zig": 1.2718,
            "goose": 1.0338
          }
        },
        {
          "name": "prefix_hist",
          "variant": "optimized",
          "ns": {
            "dew": 149611,
            "dew_cc": 169650,
            "c": 120000,
            "rust": 241215,
            "zig": 152052,
            "goose": 126198
          },
          "ratios": {
            "dew": 1.2468,
            "dew_cc": 1.4138,
            "c": 1.0,
            "rust": 2.0101,
            "zig": 1.2671,
            "goose": 1.0516
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "idiomatic",
          "ns": {
            "dew": 4469000,
            "dew_cc": 4802666,
            "c": 4270333,
            "rust": 4341861,
            "zig": 4341333,
            "goose": 4342666
          },
          "ratios": {
            "dew": 1.0465,
            "dew_cc": 1.1247,
            "c": 1.0,
            "rust": 1.0167,
            "zig": 1.0166,
            "goose": 1.0169
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "optimized",
          "ns": {
            "dew": 2124571,
            "dew_cc": 4800333,
            "c": 4286333,
            "rust": 4341027,
            "zig": 1289909,
            "goose": null
          },
          "ratios": {
            "dew": 0.4957,
            "dew_cc": 1.1199,
            "c": 1.0,
            "rust": 1.0128,
            "zig": 0.3009,
            "goose": null
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.1622,
          "dew_cc": 1.1616,
          "c": 1.0,
          "rust": 1.3931,
          "zig": 1.1178,
          "goose": 0.9754
        },
        "idiomatic": {
          "dew": 1.0849,
          "dew_cc": 1.1347,
          "c": 1.0,
          "rust": 1.1595,
          "zig": 1.7159,
          "goose": 1.0263
        },
        "optimized": {
          "dew": 1.2449,
          "dew_cc": 1.1891,
          "c": 1.0,
          "rust": 1.6737,
          "zig": 0.7281,
          "goose": 0.9113
        }
      },
      "buildMs": {
        "dew": 343.9,
        "dew_cc": 392.9,
        "c": 198.1,
        "rust": 2085.9,
        "zig": 510.5,
        "goose": 536.5
      },
      "binKiB": {
        "dew": 419.8,
        "dew_cc": 536.4,
        "c": 66.9,
        "rust": 433.7,
        "zig": 86.5,
        "goose": 74.0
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
            "dew": 2480500,
            "dew_cc": 2979666,
            "c": 2620666,
            "rust": 2620819,
            "zig": 2621000,
            "goose": 2620000
          },
          "ratios": {
            "dew": 0.9465,
            "dew_cc": 1.137,
            "c": 1.0,
            "rust": 1.0001,
            "zig": 1.0001,
            "goose": 0.9997
          }
        },
        {
          "name": "crc32",
          "variant": "optimized",
          "ns": {
            "dew": 333463,
            "dew_cc": 529035,
            "c": 321488,
            "rust": 605175,
            "zig": 322111,
            "goose": 331348
          },
          "ratios": {
            "dew": 1.0372,
            "dew_cc": 1.6456,
            "c": 1.0,
            "rust": 1.8824,
            "zig": 1.0019,
            "goose": 1.0307
          }
        },
        {
          "name": "xxhash64",
          "variant": "idiomatic",
          "ns": {
            "dew": 207225,
            "dew_cc": 71690,
            "c": 71757,
            "rust": 341067,
            "zig": 71770,
            "goose": 71865
          },
          "ratios": {
            "dew": 2.8879,
            "dew_cc": 0.9991,
            "c": 1.0,
            "rust": 4.7531,
            "zig": 1.0002,
            "goose": 1.0015
          }
        },
        {
          "name": "xxhash64",
          "variant": "optimized",
          "ns": {
            "dew": 71840,
            "dew_cc": 74376,
            "c": 71660,
            "rust": 71651,
            "zig": 71715,
            "goose": 71885
          },
          "ratios": {
            "dew": 1.0025,
            "dew_cc": 1.0379,
            "c": 1.0,
            "rust": 0.9999,
            "zig": 1.0008,
            "goose": 1.0031
          }
        },
        {
          "name": "varint_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 1568222,
            "dew_cc": 1447333,
            "c": 1273600,
            "rust": 1313037,
            "zig": 1275900,
            "goose": 1374400
          },
          "ratios": {
            "dew": 1.2313,
            "dew_cc": 1.1364,
            "c": 1.0,
            "rust": 1.031,
            "zig": 1.0018,
            "goose": 1.0791
          }
        },
        {
          "name": "varint_codec",
          "variant": "optimized",
          "ns": {
            "dew": 1188666,
            "dew_cc": 1208750,
            "c": 935533,
            "rust": 913072,
            "zig": 997500,
            "goose": 1101692
          },
          "ratios": {
            "dew": 1.2706,
            "dew_cc": 1.292,
            "c": 1.0,
            "rust": 0.976,
            "zig": 1.0662,
            "goose": 1.1776
          }
        },
        {
          "name": "utf8_count",
          "variant": "idiomatic",
          "ns": {
            "dew": 313581,
            "dew_cc": 295511,
            "c": 218641,
            "rust": 211392,
            "zig": 216212,
            "goose": 215645
          },
          "ratios": {
            "dew": 1.4342,
            "dew_cc": 1.3516,
            "c": 1.0,
            "rust": 0.9668,
            "zig": 0.9889,
            "goose": 0.9863
          }
        },
        {
          "name": "utf8_count",
          "variant": "optimized",
          "ns": {
            "dew": 147393,
            "dew_cc": 289666,
            "c": 214031,
            "rust": 211360,
            "zig": 58040,
            "goose": 80331
          },
          "ratios": {
            "dew": 0.6887,
            "dew_cc": 1.3534,
            "c": 1.0,
            "rust": 0.9875,
            "zig": 0.2712,
            "goose": 0.3753
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.2032,
          "dew_cc": 1.2292,
          "c": 1.0,
          "rust": 1.3085,
          "zig": 0.8556,
          "goose": 0.914
        },
        "idiomatic": {
          "dew": 1.4823,
          "dew_cc": 1.1493,
          "c": 1.0,
          "rust": 1.4754,
          "zig": 0.9977,
          "goose": 1.016
        },
        "optimized": {
          "dew": 0.9767,
          "dew_cc": 1.3146,
          "c": 1.0,
          "rust": 1.1605,
          "zig": 0.7338,
          "goose": 0.8222
        }
      },
      "buildMs": {
        "dew": 347.5,
        "dew_cc": 369.2,
        "c": 130.2,
        "rust": 2173.3,
        "zig": 471.0,
        "goose": 475.0
      },
      "binKiB": {
        "dew": 419.8,
        "dew_cc": 460.9,
        "c": 50.3,
        "rust": 434.6,
        "zig": 69.4,
        "goose": 74.2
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
            "dew": 350320,
            "dew_cc": 474166,
            "c": 370653,
            "rust": 436074,
            "zig": 374280,
            "goose": 195891
          },
          "ratios": {
            "dew": 0.9451,
            "dew_cc": 1.2793,
            "c": 1.0,
            "rust": 1.1765,
            "zig": 1.0098,
            "goose": 0.5285
          }
        },
        {
          "name": "knapsack_dp",
          "variant": "optimized",
          "ns": {
            "dew": 177581,
            "dew_cc": 378864,
            "c": 410058,
            "rust": 435984,
            "zig": 64054,
            "goose": 178500
          },
          "ratios": {
            "dew": 0.4331,
            "dew_cc": 0.9239,
            "c": 1.0,
            "rust": 1.0632,
            "zig": 0.1562,
            "goose": 0.4353
          }
        },
        {
          "name": "edit_distance",
          "variant": "idiomatic",
          "ns": {
            "dew": 833411,
            "dew_cc": 880470,
            "c": 364125,
            "rust": 362473,
            "zig": 363175,
            "goose": 363250
          },
          "ratios": {
            "dew": 2.2888,
            "dew_cc": 2.418,
            "c": 1.0,
            "rust": 0.9955,
            "zig": 0.9974,
            "goose": 0.9976
          }
        },
        {
          "name": "edit_distance",
          "variant": "optimized",
          "ns": {
            "dew": 16334,
            "dew_cc": 17533,
            "c": 18652,
            "rust": 18956,
            "zig": 18960,
            "goose": 19058
          },
          "ratios": {
            "dew": 0.8757,
            "dew_cc": 0.94,
            "c": 1.0,
            "rust": 1.0163,
            "zig": 1.0165,
            "goose": 1.0218
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "idiomatic",
          "ns": {
            "dew": 44583000,
            "dew_cc": 41581000,
            "c": 33677000,
            "rust": 33811542,
            "zig": 33846000,
            "goose": 33633000
          },
          "ratios": {
            "dew": 1.3238,
            "dew_cc": 1.2347,
            "c": 1.0,
            "rust": 1.004,
            "zig": 1.005,
            "goose": 0.9987
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "optimized",
          "ns": {
            "dew": 2378500,
            "dew_cc": 2824200,
            "c": 2173166,
            "rust": 2116486,
            "zig": 2164333,
            "goose": null
          },
          "ratios": {
            "dew": 1.0945,
            "dew_cc": 1.2996,
            "c": 1.0,
            "rust": 0.9739,
            "zig": 0.9959,
            "goose": null
          }
        },
        {
          "name": "astar_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 1984571,
            "dew_cc": 2000428,
            "c": 1507111,
            "rust": 1192393,
            "zig": 1483000,
            "goose": 1543000
          },
          "ratios": {
            "dew": 1.3168,
            "dew_cc": 1.3273,
            "c": 1.0,
            "rust": 0.7912,
            "zig": 0.984,
            "goose": 1.0238
          }
        },
        {
          "name": "astar_grid",
          "variant": "optimized",
          "ns": {
            "dew": 645285,
            "dew_cc": 1907428,
            "c": 952714,
            "rust": 949663,
            "zig": 928933,
            "goose": 996000
          },
          "ratios": {
            "dew": 0.6773,
            "dew_cc": 2.0021,
            "c": 1.0,
            "rust": 0.9968,
            "zig": 0.975,
            "goose": 1.0454
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0073,
          "dew_cc": 1.3564,
          "c": 1.0,
          "rust": 0.997,
          "zig": 0.7912,
          "goose": 0.8206
        },
        "idiomatic": {
          "dew": 1.3935,
          "dew_cc": 1.5005,
          "c": 1.0,
          "rust": 0.9821,
          "zig": 0.999,
          "goose": 0.8569
        },
        "optimized": {
          "dew": 0.7282,
          "dew_cc": 1.2261,
          "c": 1.0,
          "rust": 1.012,
          "zig": 0.6266,
          "goose": 0.7747
        }
      },
      "buildMs": {
        "dew": 353.2,
        "dew_cc": 363.5,
        "c": 166.4,
        "rust": 2156.3,
        "zig": 540.0,
        "goose": 545.9
      },
      "binKiB": {
        "dew": 419.8,
        "dew_cc": 461.0,
        "c": 51.2,
        "rust": 434.2,
        "zig": 86.8,
        "goose": 74.0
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
            "dew": 3821500,
            "dew_cc": 3143333,
            "c": 3022666,
            "rust": 3129055,
            "zig": 2854000,
            "goose": 3091000
          },
          "ratios": {
            "dew": 1.2643,
            "dew_cc": 1.0399,
            "c": 1.0,
            "rust": 1.0352,
            "zig": 0.9442,
            "goose": 1.0226
          }
        },
        {
          "name": "huffman_codec",
          "variant": "optimized",
          "ns": {
            "dew": 520074,
            "dew_cc": 697150,
            "c": 578400,
            "rust": 568804,
            "zig": 599000,
            "goose": 583640
          },
          "ratios": {
            "dew": 0.8992,
            "dew_cc": 1.2053,
            "c": 1.0,
            "rust": 0.9834,
            "zig": 1.0356,
            "goose": 1.0091
          }
        },
        {
          "name": "hex_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 4417666,
            "dew_cc": 6297500,
            "c": 1299777,
            "rust": 1746678,
            "zig": 1637750,
            "goose": 457700
          },
          "ratios": {
            "dew": 3.3988,
            "dew_cc": 4.8451,
            "c": 1.0,
            "rust": 1.3438,
            "zig": 1.26,
            "goose": 0.3521
          }
        },
        {
          "name": "hex_codec",
          "variant": "optimized",
          "ns": {
            "dew": 320386,
            "dew_cc": 629304,
            "c": 336302,
            "rust": 383993,
            "zig": 412828,
            "goose": 330410
          },
          "ratios": {
            "dew": 0.9527,
            "dew_cc": 1.8712,
            "c": 1.0,
            "rust": 1.1418,
            "zig": 1.2276,
            "goose": 0.9825
          }
        },
        {
          "name": "glob_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 146671000,
            "dew_cc": 123327000,
            "c": 83352000,
            "rust": 110810292,
            "zig": 96516000,
            "goose": 124885000
          },
          "ratios": {
            "dew": 1.7597,
            "dew_cc": 1.4796,
            "c": 1.0,
            "rust": 1.3294,
            "zig": 1.1579,
            "goose": 1.4983
          }
        },
        {
          "name": "glob_match",
          "variant": "optimized",
          "ns": {
            "dew": 404028,
            "dew_cc": 2060142,
            "c": 1410000,
            "rust": 1469758,
            "zig": 1430700,
            "goose": 1838125
          },
          "ratios": {
            "dew": 0.2865,
            "dew_cc": 1.4611,
            "c": 1.0,
            "rust": 1.0424,
            "zig": 1.0147,
            "goose": 1.3036
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 6018500,
            "dew_cc": 5916500,
            "c": 3124750,
            "rust": 5919437,
            "zig": 5547000,
            "goose": 5762000
          },
          "ratios": {
            "dew": 1.9261,
            "dew_cc": 1.8934,
            "c": 1.0,
            "rust": 1.8944,
            "zig": 1.7752,
            "goose": 1.844
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "optimized",
          "ns": {
            "dew": 249790,
            "dew_cc": 335971,
            "c": 249452,
            "rust": 271014,
            "zig": 278720,
            "goose": 259790
          },
          "ratios": {
            "dew": 1.0014,
            "dew_cc": 1.3468,
            "c": 1.0,
            "rust": 1.0864,
            "zig": 1.1173,
            "goose": 1.0414
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.1728,
          "dew_cc": 1.6773,
          "c": 1.0,
          "rust": 1.2053,
          "zig": 1.1705,
          "goose": 1.0372
        },
        "idiomatic": {
          "dew": 1.9535,
          "dew_cc": 1.9383,
          "c": 1.0,
          "rust": 1.3681,
          "zig": 1.2505,
          "goose": 0.9987
        },
        "optimized": {
          "dew": 0.7041,
          "dew_cc": 1.4515,
          "c": 1.0,
          "rust": 1.0619,
          "zig": 1.0957,
          "goose": 1.0771
        }
      },
      "buildMs": {
        "dew": 362.0,
        "dew_cc": 372.1,
        "c": 206.9,
        "rust": 2340.7,
        "zig": 642.4,
        "goose": 919.8
      },
      "binKiB": {
        "dew": 452.3,
        "dew_cc": 478.0,
        "c": 51.9,
        "rust": 450.9,
        "zig": 89.9,
        "goose": 91.2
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
            "dew": 1845000,
            "dew_cc": 4210500,
            "c": 3860500,
            "rust": 1627016,
            "zig": 2793333,
            "goose": 1902400
          },
          "ratios": {
            "dew": 0.4779,
            "dew_cc": 1.0907,
            "c": 1.0,
            "rust": 0.4215,
            "zig": 0.7236,
            "goose": 0.4928
          }
        },
        {
          "name": "convex_hull",
          "variant": "optimized",
          "ns": {
            "dew": 354825,
            "dew_cc": 301914,
            "c": 209687,
            "rust": 209471,
            "zig": 209567,
            "goose": 210074
          },
          "ratios": {
            "dew": 1.6922,
            "dew_cc": 1.4398,
            "c": 1.0,
            "rust": 0.999,
            "zig": 0.9994,
            "goose": 1.0018
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "idiomatic",
          "ns": {
            "dew": 515629,
            "dew_cc": 4612000,
            "c": 2548800,
            "rust": 2734325,
            "zig": 2569400,
            "goose": 2524600
          },
          "ratios": {
            "dew": 0.2023,
            "dew_cc": 1.8095,
            "c": 1.0,
            "rust": 1.0728,
            "zig": 1.0081,
            "goose": 0.9905
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "optimized",
          "ns": {
            "dew": 23970,
            "dew_cc": 49662,
            "c": 28807,
            "rust": 44832,
            "zig": 29789,
            "goose": 29814
          },
          "ratios": {
            "dew": 0.8321,
            "dew_cc": 1.724,
            "c": 1.0,
            "rust": 1.5563,
            "zig": 1.0341,
            "goose": 1.035
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "idiomatic",
          "ns": {
            "dew": 42765000,
            "dew_cc": 34485000,
            "c": 33538000,
            "rust": 41427042,
            "zig": 41919000,
            "goose": 31663000
          },
          "ratios": {
            "dew": 1.2751,
            "dew_cc": 1.0282,
            "c": 1.0,
            "rust": 1.2352,
            "zig": 1.2499,
            "goose": 0.9441
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "optimized",
          "ns": {
            "dew": 669650,
            "dew_cc": 2060142,
            "c": 1534333,
            "rust": 1547384,
            "zig": 1475333,
            "goose": 1596750
          },
          "ratios": {
            "dew": 0.4364,
            "dew_cc": 1.3427,
            "c": 1.0,
            "rust": 1.0085,
            "zig": 0.9615,
            "goose": 1.0407
          }
        },
        {
          "name": "triangle_raster",
          "variant": "idiomatic",
          "ns": {
            "dew": 2330166,
            "dew_cc": 2419666,
            "c": 2041857,
            "rust": 2056250,
            "zig": 2047000,
            "goose": 2011000
          },
          "ratios": {
            "dew": 1.1412,
            "dew_cc": 1.185,
            "c": 1.0,
            "rust": 1.007,
            "zig": 1.0025,
            "goose": 0.9849
          }
        },
        {
          "name": "triangle_raster",
          "variant": "optimized",
          "ns": {
            "dew": 986714,
            "dew_cc": 2386166,
            "c": 2051000,
            "rust": 2055994,
            "zig": 541800,
            "goose": 688714
          },
          "ratios": {
            "dew": 0.4811,
            "dew_cc": 1.1634,
            "c": 1.0,
            "rust": 1.0024,
            "zig": 0.2642,
            "goose": 0.3358
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.672,
          "dew_cc": 1.3219,
          "c": 1.0,
          "rust": 0.9847,
          "zig": 0.8366,
          "goose": 0.798
        },
        "idiomatic": {
          "dew": 0.6124,
          "dew_cc": 1.2453,
          "c": 1.0,
          "rust": 0.866,
          "zig": 0.9778,
          "goose": 0.8208
        },
        "optimized": {
          "dew": 0.7374,
          "dew_cc": 1.4033,
          "c": 1.0,
          "rust": 1.1197,
          "zig": 0.7158,
          "goose": 0.7759
        }
      },
      "buildMs": {
        "dew": 387.5,
        "dew_cc": 370.5,
        "c": 189.2,
        "rust": 2236.4,
        "zig": 7780.3,
        "goose": 678.5
      },
      "binKiB": {
        "dew": 517.5,
        "dew_cc": 461.8,
        "c": 51.8,
        "rust": 451.6,
        "zig": 404.1,
        "goose": 91.0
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
            "dew": 1452333,
            "dew_cc": 2563333,
            "c": 3028000,
            "rust": 3035791,
            "zig": 3036333,
            "goose": 3040333
          },
          "ratios": {
            "dew": 0.4796,
            "dew_cc": 0.8465,
            "c": 1.0,
            "rust": 1.0026,
            "zig": 1.0028,
            "goose": 1.0041
          }
        },
        {
          "name": "bigint_mul",
          "variant": "optimized",
          "ns": {
            "dew": 680571,
            "dew_cc": 990071,
            "c": 569880,
            "rust": 562793,
            "zig": 576040,
            "goose": 556884
          },
          "ratios": {
            "dew": 1.1942,
            "dew_cc": 1.7373,
            "c": 1.0,
            "rust": 0.9876,
            "zig": 1.0108,
            "goose": 0.9772
          }
        },
        {
          "name": "game_of_life",
          "variant": "idiomatic",
          "ns": {
            "dew": 16428000,
            "dew_cc": 21472000,
            "c": 15509000,
            "rust": 30209708,
            "zig": 22892000,
            "goose": 8140000
          },
          "ratios": {
            "dew": 1.0593,
            "dew_cc": 1.3845,
            "c": 1.0,
            "rust": 1.9479,
            "zig": 1.476,
            "goose": 0.5249
          }
        },
        {
          "name": "game_of_life",
          "variant": "optimized",
          "ns": {
            "dew": 298234,
            "dew_cc": 319325,
            "c": 264705,
            "rust": 243153,
            "zig": 260884,
            "goose": 284647
          },
          "ratios": {
            "dew": 1.1267,
            "dew_cc": 1.2063,
            "c": 1.0,
            "rust": 0.9186,
            "zig": 0.9856,
            "goose": 1.0753
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "idiomatic",
          "ns": {
            "dew": 3475500,
            "dew_cc": 2935000,
            "c": 2602200,
            "rust": 2836010,
            "zig": 2598200,
            "goose": 2627400
          },
          "ratios": {
            "dew": 1.3356,
            "dew_cc": 1.1279,
            "c": 1.0,
            "rust": 1.0899,
            "zig": 0.9985,
            "goose": 1.0097
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "optimized",
          "ns": {
            "dew": 193626,
            "dew_cc": 1241272,
            "c": 955733,
            "rust": 2836239,
            "zig": 816444,
            "goose": 917937
          },
          "ratios": {
            "dew": 0.2026,
            "dew_cc": 1.2988,
            "c": 1.0,
            "rust": 2.9676,
            "zig": 0.8543,
            "goose": 0.9605
          }
        },
        {
          "name": "bloom_filter",
          "variant": "idiomatic",
          "ns": {
            "dew": 2383400,
            "dew_cc": 2212666,
            "c": 1541666,
            "rust": 1705687,
            "zig": 1837142,
            "goose": 1831285
          },
          "ratios": {
            "dew": 1.546,
            "dew_cc": 1.4352,
            "c": 1.0,
            "rust": 1.1064,
            "zig": 1.1917,
            "goose": 1.1879
          }
        },
        {
          "name": "bloom_filter",
          "variant": "optimized",
          "ns": {
            "dew": 1941714,
            "dew_cc": 961933,
            "c": 585333,
            "rust": 556916,
            "zig": 557500,
            "goose": 548269
          },
          "ratios": {
            "dew": 3.3173,
            "dew_cc": 1.6434,
            "c": 1.0,
            "rust": 0.9515,
            "zig": 0.9524,
            "goose": 0.9367
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9934,
          "dew_cc": 1.3065,
          "c": 1.0,
          "rust": 1.2519,
          "zig": 1.0455,
          "goose": 0.9377
        },
        "idiomatic": {
          "dew": 1.012,
          "dew_cc": 1.1736,
          "c": 1.0,
          "rust": 1.2388,
          "zig": 1.152,
          "goose": 0.8916
        },
        "optimized": {
          "dew": 0.9752,
          "dew_cc": 1.4543,
          "c": 1.0,
          "rust": 1.2651,
          "zig": 0.9488,
          "goose": 0.986
        }
      },
      "buildMs": {
        "dew": 346.9,
        "dew_cc": 367.8,
        "c": 211.8,
        "rust": 2303.4,
        "zig": 652.0,
        "goose": 427.6
      },
      "binKiB": {
        "dew": 419.7,
        "dew_cc": 461.3,
        "c": 67.5,
        "rust": 450.3,
        "zig": 86.9,
        "goose": 74.3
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
      "dew": 0.8289,
      "dew_cc": 1.2771,
      "c": 1.0,
      "rust": 1.1023,
      "zig": 1.0415,
      "goose": 1.3238
    },
    "idiomatic": {
      "dew": 1.1224,
      "dew_cc": 1.3076,
      "c": 1.0,
      "rust": 1.0895,
      "zig": 1.0802,
      "goose": 1.7111
    },
    "optimized": {
      "dew": 0.6006,
      "dew_cc": 1.2454,
      "c": 1.0,
      "rust": 1.116,
      "zig": 1.002,
      "goose": 1.0079
    }
  },
  "buildSummary": {
    "medianCompileMs": {
      "dew": 17.6,
      "dew_cc": 24.1,
      "c": 158.7,
      "rust": 1900.8,
      "zig": 729.2,
      "goose": 558.5
    },
    "medianBinKiB": {
      "dew": 248.2,
      "dew_cc": 115.8,
      "c": 1676.2,
      "rust": 2771.4,
      "zig": 1490.3,
      "goose": 2487.8
    },
    "selfHost": [
      {
        "target": "x86_64 rel",
        "time": "1055.2 ms",
        "rss": "22.8 MiB"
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
            "dew": 78375196,
            "dew_cc": 115557920,
            "c": 69825452,
            "rust": 61613207,
            "zig": 67722953,
            "goose": 77641697
          },
          "ratios": {
            "dew": 1.1224,
            "dew_cc": 1.655,
            "c": 1.0,
            "rust": 0.8824,
            "zig": 0.9699,
            "goose": 1.1119
          }
        },
        {
          "name": "nbody",
          "variant": "optimized",
          "ns": {
            "dew": 42182971,
            "dew_cc": 115521670,
            "c": 69847452,
            "rust": 61613707,
            "zig": 68441203,
            "goose": 62811956
          },
          "ratios": {
            "dew": 0.6039,
            "dew_cc": 1.6539,
            "c": 1.0,
            "rust": 0.8821,
            "zig": 0.9799,
            "goose": 0.8993
          }
        },
        {
          "name": "mandelbrot",
          "variant": "idiomatic",
          "ns": {
            "dew": 98461933,
            "dew_cc": 98516932,
            "c": 98669682,
            "rust": 119446418,
            "zig": 119434918,
            "goose": 119431418
          },
          "ratios": {
            "dew": 0.9979,
            "dew_cc": 0.9985,
            "c": 1.0,
            "rust": 1.2106,
            "zig": 1.2105,
            "goose": 1.2104
          }
        },
        {
          "name": "mandelbrot",
          "variant": "optimized",
          "ns": {
            "dew": 7685744,
            "dew_cc": 10765493,
            "c": 9767493,
            "rust": 10958992,
            "zig": 7034995,
            "goose": 6387370
          },
          "ratios": {
            "dew": 0.7869,
            "dew_cc": 1.1022,
            "c": 1.0,
            "rust": 1.122,
            "zig": 0.7202,
            "goose": 0.6539
          }
        },
        {
          "name": "matmul",
          "variant": "idiomatic",
          "ns": {
            "dew": 31187229,
            "dew_cc": 36889975,
            "c": 30664479,
            "rust": 40619472,
            "zig": 40590472,
            "goose": 138291154
          },
          "ratios": {
            "dew": 1.017,
            "dew_cc": 1.203,
            "c": 1.0,
            "rust": 1.3246,
            "zig": 1.3237,
            "goose": 4.5098
          }
        },
        {
          "name": "matmul",
          "variant": "optimized",
          "ns": {
            "dew": 5515121,
            "dew_cc": 37518724,
            "c": 29554979,
            "rust": 39797723,
            "zig": 9368994,
            "goose": 34533226
          },
          "ratios": {
            "dew": 0.1866,
            "dew_cc": 1.2695,
            "c": 1.0,
            "rust": 1.3466,
            "zig": 0.317,
            "goose": 1.1684
          }
        },
        {
          "name": "spectral_norm",
          "variant": "idiomatic",
          "ns": {
            "dew": 264920817,
            "dew_cc": 303326541,
            "c": 273456562,
            "rust": 309757287,
            "zig": 303368291,
            "goose": 321475279
          },
          "ratios": {
            "dew": 0.9688,
            "dew_cc": 1.1092,
            "c": 1.0,
            "rust": 1.1327,
            "zig": 1.1094,
            "goose": 1.1756
          }
        },
        {
          "name": "spectral_norm",
          "variant": "optimized",
          "ns": {
            "dew": 55795961,
            "dew_cc": 303326291,
            "c": 273447811,
            "rust": 309725036,
            "zig": 259261571,
            "goose": 297807295
          },
          "ratios": {
            "dew": 0.204,
            "dew_cc": 1.1093,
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
            "dew": 12613991,
            "dew_cc": 14001991,
            "c": 12095742,
            "rust": 10918242,
            "zig": 11083993,
            "goose": 13786491
          },
          "ratios": {
            "dew": 1.0428,
            "dew_cc": 1.1576,
            "c": 1.0,
            "rust": 0.9027,
            "zig": 0.9164,
            "goose": 1.1398
          }
        },
        {
          "name": "raytrace_spheres",
          "variant": "optimized",
          "ns": {
            "dew": 11286492,
            "dew_cc": 14005740,
            "c": 12098242,
            "rust": 10917243,
            "zig": 5128371,
            "goose": 7581995
          },
          "ratios": {
            "dew": 0.9329,
            "dew_cc": 1.1577,
            "c": 1.0,
            "rust": 0.9024,
            "zig": 0.4239,
            "goose": 0.6267
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6743,
          "dew_cc": 1.2246,
          "c": 1.0,
          "rust": 1.0702,
          "zig": 0.8227,
          "goose": 1.1433
        },
        "idiomatic": {
          "dew": 1.0285,
          "dew_cc": 1.2061,
          "c": 1.0,
          "rust": 1.0767,
          "zig": 1.0958,
          "goose": 1.5207
        },
        "optimized": {
          "dew": 0.4421,
          "dew_cc": 1.2434,
          "c": 1.0,
          "rust": 1.0638,
          "zig": 0.6177,
          "goose": 0.8595
        }
      },
      "buildMs": {
        "dew": 524.9,
        "dew_cc": 36.6,
        "c": 136.3,
        "rust": 2111.8,
        "zig": 740.1,
        "goose": 1103.5
      },
      "binKiB": {
        "dew": 254.2,
        "dew_cc": 115.5,
        "c": 1672.2,
        "rust": 2767.6,
        "zig": 1493.3,
        "goose": 2485.9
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
            "dew": 17689737,
            "dew_cc": 24289983,
            "c": 20866986,
            "rust": 23396984,
            "zig": 18961737,
            "goose": 17924238
          },
          "ratios": {
            "dew": 0.8477,
            "dew_cc": 1.164,
            "c": 1.0,
            "rust": 1.1212,
            "zig": 0.9087,
            "goose": 0.859
          }
        },
        {
          "name": "sieve",
          "variant": "optimized",
          "ns": {
            "dew": 2416898,
            "dew_cc": 5346121,
            "c": 5362121,
            "rust": 23138234,
            "zig": 4610247,
            "goose": 4617663
          },
          "ratios": {
            "dew": 0.4507,
            "dew_cc": 0.997,
            "c": 1.0,
            "rust": 4.3151,
            "zig": 0.8598,
            "goose": 0.8612
          }
        },
        {
          "name": "sha256",
          "variant": "idiomatic",
          "ns": {
            "dew": 6250996,
            "dew_cc": 8022495,
            "c": 8209244,
            "rust": 7904244,
            "zig": 7842745,
            "goose": 7864245
          },
          "ratios": {
            "dew": 0.7615,
            "dew_cc": 0.9773,
            "c": 1.0,
            "rust": 0.9628,
            "zig": 0.9554,
            "goose": 0.958
          }
        },
        {
          "name": "sha256",
          "variant": "optimized",
          "ns": {
            "dew": 6239121,
            "dew_cc": 8716744,
            "c": 7609245,
            "rust": 6848245,
            "zig": 7933994,
            "goose": 8110744
          },
          "ratios": {
            "dew": 0.8199,
            "dew_cc": 1.1455,
            "c": 1.0,
            "rust": 0.9,
            "zig": 1.0427,
            "goose": 1.0659
          }
        },
        {
          "name": "chacha20",
          "variant": "idiomatic",
          "ns": {
            "dew": 8594244,
            "dew_cc": 10748742,
            "c": 11314243,
            "rust": 10802493,
            "zig": 11324243,
            "goose": 11325242
          },
          "ratios": {
            "dew": 0.7596,
            "dew_cc": 0.95,
            "c": 1.0,
            "rust": 0.9548,
            "zig": 1.0009,
            "goose": 1.001
          }
        },
        {
          "name": "chacha20",
          "variant": "optimized",
          "ns": {
            "dew": 7238120,
            "dew_cc": 10746993,
            "c": 11314493,
            "rust": 10803242,
            "zig": 43340220,
            "goose": 24131483
          },
          "ratios": {
            "dew": 0.6397,
            "dew_cc": 0.9498,
            "c": 1.0,
            "rust": 0.9548,
            "zig": 3.8305,
            "goose": 2.1328
          }
        },
        {
          "name": "fft",
          "variant": "idiomatic",
          "ns": {
            "dew": 2498698,
            "dew_cc": 4162330,
            "c": 2527398,
            "rust": 2152915,
            "zig": 3004247,
            "goose": 9562993
          },
          "ratios": {
            "dew": 0.9886,
            "dew_cc": 1.6469,
            "c": 1.0,
            "rust": 0.8518,
            "zig": 1.1887,
            "goose": 3.7837
          }
        },
        {
          "name": "fft",
          "variant": "optimized",
          "ns": {
            "dew": 2357748,
            "dew_cc": 3124622,
            "c": 3335435,
            "rust": 2152623,
            "zig": 1683686,
            "goose": 9373744
          },
          "ratios": {
            "dew": 0.7069,
            "dew_cc": 0.9368,
            "c": 1.0,
            "rust": 0.6454,
            "zig": 0.5048,
            "goose": 2.8104
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7304,
          "dew_cc": 1.0769,
          "c": 1.0,
          "rust": 1.0973,
          "zig": 1.0755,
          "goose": 1.4265
        },
        "idiomatic": {
          "dew": 0.8344,
          "dew_cc": 1.155,
          "c": 1.0,
          "rust": 0.968,
          "zig": 1.0081,
          "goose": 1.3287
        },
        "optimized": {
          "dew": 0.6394,
          "dew_cc": 1.004,
          "c": 1.0,
          "rust": 1.2438,
          "zig": 1.1474,
          "goose": 1.5315
        }
      },
      "buildMs": {
        "dew": 14.9,
        "dew_cc": 31.3,
        "c": 209.9,
        "rust": 1913.4,
        "zig": 809.6,
        "goose": 554.0
      },
      "binKiB": {
        "dew": 214.2,
        "dew_cc": 120.0,
        "c": 1721.3,
        "rust": 2762.1,
        "zig": 1516.5,
        "goose": 2497.2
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
            "dew": 1087191,
            "dew_cc": 1016195,
            "c": 984392,
            "rust": 1170770,
            "zig": 673937,
            "goose": 1109883
          },
          "ratios": {
            "dew": 1.1044,
            "dew_cc": 1.0323,
            "c": 1.0,
            "rust": 1.1893,
            "zig": 0.6846,
            "goose": 1.1275
          }
        },
        {
          "name": "json_parse",
          "variant": "optimized",
          "ns": {
            "dew": 714112,
            "dew_cc": 1016213,
            "c": 978481,
            "rust": 1168645,
            "zig": 3004747,
            "goose": 624999
          },
          "ratios": {
            "dew": 0.7298,
            "dew_cc": 1.0386,
            "c": 1.0,
            "rust": 1.1943,
            "zig": 3.0708,
            "goose": 0.6387
          }
        },
        {
          "name": "csv_parse",
          "variant": "idiomatic",
          "ns": {
            "dew": 4723663,
            "dew_cc": 5694621,
            "c": 5933996,
            "rust": 5938996,
            "zig": 5095996,
            "goose": 5358871
          },
          "ratios": {
            "dew": 0.796,
            "dew_cc": 0.9597,
            "c": 1.0,
            "rust": 1.0008,
            "zig": 0.8588,
            "goose": 0.9031
          }
        },
        {
          "name": "csv_parse",
          "variant": "optimized",
          "ns": {
            "dew": 4748746,
            "dew_cc": 5691496,
            "c": 5932121,
            "rust": 5465871,
            "zig": 10313493,
            "goose": 4104414
          },
          "ratios": {
            "dew": 0.8005,
            "dew_cc": 0.9594,
            "c": 1.0,
            "rust": 0.9214,
            "zig": 1.7386,
            "goose": 0.6919
          }
        },
        {
          "name": "base64",
          "variant": "idiomatic",
          "ns": {
            "dew": 2620248,
            "dew_cc": 3452164,
            "c": 2344148,
            "rust": 2606123,
            "zig": 2313348,
            "goose": 3101685
          },
          "ratios": {
            "dew": 1.1178,
            "dew_cc": 1.4727,
            "c": 1.0,
            "rust": 1.1118,
            "zig": 0.9869,
            "goose": 1.3232
          }
        },
        {
          "name": "base64",
          "variant": "optimized",
          "ns": {
            "dew": 1541554,
            "dew_cc": 2646398,
            "c": 2283206,
            "rust": 2119998,
            "zig": 2338540,
            "goose": 2740348
          },
          "ratios": {
            "dew": 0.6752,
            "dew_cc": 1.1591,
            "c": 1.0,
            "rust": 0.9285,
            "zig": 1.0242,
            "goose": 1.2002
          }
        },
        {
          "name": "lz_compress",
          "variant": "idiomatic",
          "ns": {
            "dew": 2128581,
            "dew_cc": 2454198,
            "c": 1746534,
            "rust": 2429498,
            "zig": 1866248,
            "goose": 2505648
          },
          "ratios": {
            "dew": 1.2187,
            "dew_cc": 1.4052,
            "c": 1.0,
            "rust": 1.391,
            "zig": 1.0685,
            "goose": 1.4346
          }
        },
        {
          "name": "lz_compress",
          "variant": "optimized",
          "ns": {
            "dew": 2267206,
            "dew_cc": 2569598,
            "c": 1887820,
            "rust": 1977998,
            "zig": 1846842,
            "goose": 1888855
          },
          "ratios": {
            "dew": 1.201,
            "dew_cc": 1.3611,
            "c": 1.0,
            "rust": 1.0478,
            "zig": 0.9783,
            "goose": 1.0005
          }
        },
        {
          "name": "expr_eval",
          "variant": "idiomatic",
          "ns": {
            "dew": 4355747,
            "dew_cc": 13933491,
            "c": 3822914,
            "rust": 3770914,
            "zig": 3652810,
            "goose": 9441994
          },
          "ratios": {
            "dew": 1.1394,
            "dew_cc": 3.6447,
            "c": 1.0,
            "rust": 0.9864,
            "zig": 0.9555,
            "goose": 2.4698
          }
        },
        {
          "name": "expr_eval",
          "variant": "optimized",
          "ns": {
            "dew": 2935398,
            "dew_cc": 3403497,
            "c": 2562098,
            "rust": 2584248,
            "zig": 2800298,
            "goose": 2533648
          },
          "ratios": {
            "dew": 1.1457,
            "dew_cc": 1.3284,
            "c": 1.0,
            "rust": 1.0086,
            "zig": 1.093,
            "goose": 0.9889
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9704,
          "dew_cc": 1.3162,
          "c": 1.0,
          "rust": 1.0697,
          "zig": 1.1323,
          "goose": 1.0962
        },
        "idiomatic": {
          "dew": 1.0641,
          "dew_cc": 1.4952,
          "c": 1.0,
          "rust": 1.1267,
          "zig": 0.9006,
          "goose": 1.367
        },
        "optimized": {
          "dew": 0.885,
          "dew_cc": 1.1587,
          "c": 1.0,
          "rust": 1.0155,
          "zig": 1.4236,
          "goose": 0.879
        }
      },
      "buildMs": {
        "dew": 20.0,
        "dew_cc": 23.7,
        "c": 185.9,
        "rust": 2007.2,
        "zig": 1610.1,
        "goose": 457.0
      },
      "binKiB": {
        "dew": 246.2,
        "dew_cc": 119.8,
        "c": 1692.0,
        "rust": 2785.5,
        "zig": 1881.8,
        "goose": 2474.4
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
            "dew": 12089492,
            "dew_cc": 17040988,
            "c": 11981491,
            "rust": 11360742,
            "zig": 41587721,
            "goose": 61616958
          },
          "ratios": {
            "dew": 1.009,
            "dew_cc": 1.4223,
            "c": 1.0,
            "rust": 0.9482,
            "zig": 3.471,
            "goose": 5.1427
          }
        },
        {
          "name": "sort_u64",
          "variant": "optimized",
          "ns": {
            "dew": 6994995,
            "dew_cc": 11498242,
            "c": 8106745,
            "rust": 7583745,
            "zig": 8116495,
            "goose": 15217740
          },
          "ratios": {
            "dew": 0.8629,
            "dew_cc": 1.4184,
            "c": 1.0,
            "rust": 0.9355,
            "zig": 1.0012,
            "goose": 1.8772
          }
        },
        {
          "name": "sort_u32",
          "variant": "idiomatic",
          "ns": {
            "dew": 10632493,
            "dew_cc": 15220239,
            "c": 10137243,
            "rust": 9943493,
            "zig": 24113734,
            "goose": 31451229
          },
          "ratios": {
            "dew": 1.0489,
            "dew_cc": 1.5014,
            "c": 1.0,
            "rust": 0.9809,
            "zig": 2.3787,
            "goose": 3.1025
          }
        },
        {
          "name": "sort_u32",
          "variant": "optimized",
          "ns": {
            "dew": 6638245,
            "dew_cc": 10647493,
            "c": 8708994,
            "rust": 8374495,
            "zig": 8763494,
            "goose": 11399992
          },
          "ratios": {
            "dew": 0.7622,
            "dew_cc": 1.2226,
            "c": 1.0,
            "rust": 0.9616,
            "zig": 1.0063,
            "goose": 1.309
          }
        },
        {
          "name": "binary_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 25055482,
            "dew_cc": 27488981,
            "c": 24576983,
            "rust": 23076484,
            "zig": 22680234,
            "goose": 40399973
          },
          "ratios": {
            "dew": 1.0195,
            "dew_cc": 1.1185,
            "c": 1.0,
            "rust": 0.9389,
            "zig": 0.9228,
            "goose": 1.6438
          }
        },
        {
          "name": "binary_search",
          "variant": "optimized",
          "ns": {
            "dew": 8234494,
            "dew_cc": 24861483,
            "c": 22368985,
            "rust": 22138984,
            "zig": 22945235,
            "goose": 41847721
          },
          "ratios": {
            "dew": 0.3681,
            "dew_cc": 1.1114,
            "c": 1.0,
            "rust": 0.9897,
            "zig": 1.0258,
            "goose": 1.8708
          }
        },
        {
          "name": "string_search",
          "variant": "idiomatic",
          "ns": {
            "dew": 34378226,
            "dew_cc": 279021558,
            "c": 31338479,
            "rust": 37488474,
            "zig": 29825480,
            "goose": 29928479
          },
          "ratios": {
            "dew": 1.097,
            "dew_cc": 8.9035,
            "c": 1.0,
            "rust": 1.1962,
            "zig": 0.9517,
            "goose": 0.955
          }
        },
        {
          "name": "string_search",
          "variant": "optimized",
          "ns": {
            "dew": 6791245,
            "dew_cc": 279023058,
            "c": 31083978,
            "rust": 37396974,
            "zig": 65382955,
            "goose": 52276714
          },
          "ratios": {
            "dew": 0.2185,
            "dew_cc": 8.9764,
            "c": 1.0,
            "rust": 1.2031,
            "zig": 2.1034,
            "goose": 1.6818
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7073,
          "dew_cc": 2.0927,
          "c": 1.0,
          "rust": 1.0141,
          "zig": 1.4116,
          "goose": 1.9314
        },
        "idiomatic": {
          "dew": 1.043,
          "dew_cc": 2.1474,
          "c": 1.0,
          "rust": 1.011,
          "zig": 1.641,
          "goose": 2.2371
        },
        "optimized": {
          "dew": 0.4796,
          "dew_cc": 2.0394,
          "c": 1.0,
          "rust": 1.0173,
          "zig": 1.2142,
          "goose": 1.6675
        }
      },
      "buildMs": {
        "dew": 92.2,
        "dew_cc": 21.9,
        "c": 137.8,
        "rust": 2017.1,
        "zig": 936.6,
        "goose": 548.0
      },
      "binKiB": {
        "dew": 462.0,
        "dew_cc": 111.8,
        "c": 1669.2,
        "rust": 2779.7,
        "zig": 1512.0,
        "goose": 2509.1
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
            "dew": 6850745,
            "dew_cc": 4697622,
            "c": 4448747,
            "rust": 5491496,
            "zig": 4429747,
            "goose": 17578488
          },
          "ratios": {
            "dew": 1.5399,
            "dew_cc": 1.0559,
            "c": 1.0,
            "rust": 1.2344,
            "zig": 0.9957,
            "goose": 3.9513
          }
        },
        {
          "name": "dijkstra",
          "variant": "optimized",
          "ns": {
            "dew": 2312198,
            "dew_cc": 3892914,
            "c": 3640081,
            "rust": 3590414,
            "zig": 3585414,
            "goose": 9539243
          },
          "ratios": {
            "dew": 0.6352,
            "dew_cc": 1.0695,
            "c": 1.0,
            "rust": 0.9864,
            "zig": 0.985,
            "goose": 2.6206
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "idiomatic",
          "ns": {
            "dew": 9694743,
            "dew_cc": 13822990,
            "c": 8294244,
            "rust": 8593244,
            "zig": 26455232,
            "goose": 39288473
          },
          "ratios": {
            "dew": 1.1689,
            "dew_cc": 1.6666,
            "c": 1.0,
            "rust": 1.036,
            "zig": 3.1896,
            "goose": 4.7368
          }
        },
        {
          "name": "kruskal_mst",
          "variant": "optimized",
          "ns": {
            "dew": 4355122,
            "dew_cc": 5439746,
            "c": 4916996,
            "rust": 4896996,
            "zig": 5141871,
            "goose": 9377493
          },
          "ratios": {
            "dew": 0.8857,
            "dew_cc": 1.1063,
            "c": 1.0,
            "rust": 0.9959,
            "zig": 1.0457,
            "goose": 1.9072
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "idiomatic",
          "ns": {
            "dew": 4973746,
            "dew_cc": 4187372,
            "c": 4279747,
            "rust": 4644871,
            "zig": 3362914,
            "goose": 5271996
          },
          "ratios": {
            "dew": 1.1622,
            "dew_cc": 0.9784,
            "c": 1.0,
            "rust": 1.0853,
            "zig": 0.7858,
            "goose": 1.2318
          }
        },
        {
          "name": "graph_scc_bfs",
          "variant": "optimized",
          "ns": {
            "dew": 2138348,
            "dew_cc": 2658185,
            "c": 2151790,
            "rust": 2023915,
            "zig": 2006915,
            "goose": 3764247
          },
          "ratios": {
            "dew": 0.9938,
            "dew_cc": 1.2353,
            "c": 1.0,
            "rust": 0.9406,
            "zig": 0.9327,
            "goose": 1.7494
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 1.0264,
          "dew_cc": 1.1663,
          "c": 1.0,
          "rust": 1.0423,
          "zig": 1.1569,
          "goose": 2.4215
        },
        "idiomatic": {
          "dew": 1.2789,
          "dew_cc": 1.1986,
          "c": 1.0,
          "rust": 1.1155,
          "zig": 1.3564,
          "goose": 2.8462
        },
        "optimized": {
          "dew": 0.8238,
          "dew_cc": 1.1349,
          "c": 1.0,
          "rust": 0.974,
          "zig": 0.9867,
          "goose": 2.0601
        }
      },
      "buildMs": {
        "dew": 27.3,
        "dew_cc": 21.6,
        "c": 148.7,
        "rust": 1888.3,
        "zig": 718.4,
        "goose": 582.5
      },
      "binKiB": {
        "dew": 278.2,
        "dew_cc": 111.8,
        "c": 1673.4,
        "rust": 2765.6,
        "zig": 1487.4,
        "goose": 2481.2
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
            "dew": 56082462,
            "dew_cc": 36363975,
            "c": 39452473,
            "rust": 28433980,
            "zig": 31752478,
            "goose": 44561469
          },
          "ratios": {
            "dew": 1.4215,
            "dew_cc": 0.9217,
            "c": 1.0,
            "rust": 0.7207,
            "zig": 0.8048,
            "goose": 1.1295
          }
        },
        {
          "name": "hashmap_u64",
          "variant": "optimized",
          "ns": {
            "dew": 15100739,
            "dew_cc": 24998233,
            "c": 23265484,
            "rust": 22709484,
            "zig": 23116234,
            "goose": 30419979
          },
          "ratios": {
            "dew": 0.6491,
            "dew_cc": 1.0745,
            "c": 1.0,
            "rust": 0.9761,
            "zig": 0.9936,
            "goose": 1.3075
          }
        },
        {
          "name": "hashmap_str",
          "variant": "idiomatic",
          "ns": {
            "dew": 30532479,
            "dew_cc": 11099742,
            "c": 6819495,
            "rust": 24524733,
            "zig": 7172995,
            "goose": 8975494
          },
          "ratios": {
            "dew": 4.4772,
            "dew_cc": 1.6276,
            "c": 1.0,
            "rust": 3.5963,
            "zig": 1.0518,
            "goose": 1.3162
          }
        },
        {
          "name": "hashmap_str",
          "variant": "optimized",
          "ns": {
            "dew": 1580443,
            "dew_cc": 2988435,
            "c": 2335581,
            "rust": 2194706,
            "zig": 2272331,
            "goose": 4748663
          },
          "ratios": {
            "dew": 0.6767,
            "dew_cc": 1.2795,
            "c": 1.0,
            "rust": 0.9397,
            "zig": 0.9729,
            "goose": 2.0332
          }
        },
        {
          "name": "btree_ordered",
          "variant": "stdlib",
          "ns": {
            "dew": 38126224,
            "dew_cc": 40018472,
            "c": 21437485,
            "rust": 25229983,
            "zig": 20120486,
            "goose": 51983464
          },
          "ratios": {
            "dew": 1.7785,
            "dew_cc": 1.8668,
            "c": 1.0,
            "rust": 1.1769,
            "zig": 0.9386,
            "goose": 2.4249
          }
        },
        {
          "name": "bitset_ops",
          "variant": "idiomatic",
          "ns": {
            "dew": 17011988,
            "dew_cc": 23510984,
            "c": 21575735,
            "rust": 24129983,
            "zig": 21543735,
            "goose": 36470975
          },
          "ratios": {
            "dew": 0.7885,
            "dew_cc": 1.0897,
            "c": 1.0,
            "rust": 1.1184,
            "zig": 0.9985,
            "goose": 1.6904
          }
        },
        {
          "name": "bitset_ops",
          "variant": "optimized",
          "ns": {
            "dew": 95187,
            "dew_cc": 2942948,
            "c": 2251790,
            "rust": 24054984,
            "zig": 1931284,
            "goose": 8642744
          },
          "ratios": {
            "dew": 0.0423,
            "dew_cc": 1.3069,
            "c": 1.0,
            "rust": 10.6826,
            "zig": 0.8577,
            "goose": 3.8382
          }
        },
        {
          "name": "lru_cache",
          "variant": "stdlib",
          "ns": {
            "dew": 39272223,
            "dew_cc": 9507243,
            "c": 7504494,
            "rust": 13001741,
            "zig": 17244488,
            "goose": 16462238
          },
          "ratios": {
            "dew": 5.2332,
            "dew_cc": 1.2669,
            "c": 1.0,
            "rust": 1.7325,
            "zig": 2.2979,
            "goose": 2.1937
          }
        },
        {
          "name": "fenwick_tree",
          "variant": "stdlib",
          "ns": {
            "dew": 30133229,
            "dew_cc": 28455730,
            "c": 27937230,
            "rust": 27409982,
            "zig": 26982482,
            "goose": 58768459
          },
          "ratios": {
            "dew": 1.0786,
            "dew_cc": 1.0186,
            "c": 1.0,
            "rust": 0.9811,
            "zig": 0.9658,
            "goose": 2.1036
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9926,
          "dew_cc": 1.2429,
          "c": 1.0,
          "rust": 1.5666,
          "zig": 1.0429,
          "goose": 1.8753
        },
        "idiomatic": {
          "dew": 1.9218,
          "dew_cc": 1.2566,
          "c": 1.0,
          "rust": 1.3404,
          "zig": 1.0989,
          "goose": 1.7438
        },
        "optimized": {
          "dew": 0.2648,
          "dew_cc": 1.2157,
          "c": 1.0,
          "rust": 2.1399,
          "zig": 0.9394,
          "goose": 2.1689
        }
      },
      "buildMs": {
        "dew": 18.6,
        "dew_cc": 27.1,
        "c": 208.9,
        "rust": 2188.0,
        "zig": 975.1,
        "goose": 643.3
      },
      "binKiB": {
        "dew": 266.2,
        "dew_cc": 127.9,
        "c": 1696.0,
        "rust": 2802.9,
        "zig": 1573.2,
        "goose": 2507.4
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
            "dew": 8363244,
            "dew_cc": 12160492,
            "c": 8502244,
            "rust": 11640992,
            "zig": 11262742,
            "goose": 32499727
          },
          "ratios": {
            "dew": 0.9837,
            "dew_cc": 1.4303,
            "c": 1.0,
            "rust": 1.3692,
            "zig": 1.3247,
            "goose": 3.8225
          }
        },
        {
          "name": "lu_solve",
          "variant": "optimized",
          "ns": {
            "dew": 5834121,
            "dew_cc": 9512744,
            "c": 7866995,
            "rust": 11597242,
            "zig": 3825247,
            "goose": 25909483
          },
          "ratios": {
            "dew": 0.7416,
            "dew_cc": 1.2092,
            "c": 1.0,
            "rust": 1.4742,
            "zig": 0.4862,
            "goose": 3.2934
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "idiomatic",
          "ns": {
            "dew": 9219744,
            "dew_cc": 16039239,
            "c": 10305492,
            "rust": 9829993,
            "zig": 10729993,
            "goose": 34877976
          },
          "ratios": {
            "dew": 0.8946,
            "dew_cc": 1.5564,
            "c": 1.0,
            "rust": 0.9539,
            "zig": 1.0412,
            "goose": 3.3844
          }
        },
        {
          "name": "conv2d_blur",
          "variant": "optimized",
          "ns": {
            "dew": 7612995,
            "dew_cc": 11156492,
            "c": 8173244,
            "rust": 9822743,
            "zig": 5912621,
            "goose": 19381737
          },
          "ratios": {
            "dew": 0.9315,
            "dew_cc": 1.365,
            "c": 1.0,
            "rust": 1.2018,
            "zig": 0.7234,
            "goose": 2.3714
          }
        },
        {
          "name": "prefix_hist",
          "variant": "idiomatic",
          "ns": {
            "dew": 3970747,
            "dew_cc": 8969869,
            "c": 11797492,
            "rust": 5722746,
            "zig": 6724620,
            "goose": 6894995
          },
          "ratios": {
            "dew": 0.3366,
            "dew_cc": 0.7603,
            "c": 1.0,
            "rust": 0.4851,
            "zig": 0.57,
            "goose": 0.5844
          }
        },
        {
          "name": "prefix_hist",
          "variant": "optimized",
          "ns": {
            "dew": 2236561,
            "dew_cc": 2610373,
            "c": 2186748,
            "rust": 5707246,
            "zig": 2262248,
            "goose": 5293121
          },
          "ratios": {
            "dew": 1.0228,
            "dew_cc": 1.1937,
            "c": 1.0,
            "rust": 2.6099,
            "zig": 1.0345,
            "goose": 2.4205
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "idiomatic",
          "ns": {
            "dew": 21769485,
            "dew_cc": 50002965,
            "c": 52044214,
            "rust": 49374466,
            "zig": 52041464,
            "goose": 52047714
          },
          "ratios": {
            "dew": 0.4183,
            "dew_cc": 0.9608,
            "c": 1.0,
            "rust": 0.9487,
            "zig": 0.9999,
            "goose": 1.0001
          }
        },
        {
          "name": "monte_carlo_pi",
          "variant": "optimized",
          "ns": {
            "dew": 17351738,
            "dew_cc": 50003966,
            "c": 52040715,
            "rust": 49371216,
            "zig": 31860478,
            "goose": 750
          },
          "ratios": {
            "dew": 0.3334,
            "dew_cc": 0.9609,
            "c": 1.0,
            "rust": 0.9487,
            "zig": 0.6122,
            "goose": 0.0
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.6429,
          "dew_cc": 1.1509,
          "c": 1.0,
          "rust": 1.1288,
          "zig": 0.8043,
          "goose": 0.4616
        },
        "idiomatic": {
          "dew": 0.5933,
          "dew_cc": 1.1292,
          "c": 1.0,
          "rust": 0.8805,
          "zig": 0.9416,
          "goose": 1.6583
        },
        "optimized": {
          "dew": 0.6967,
          "dew_cc": 1.173,
          "c": 1.0,
          "rust": 1.4472,
          "zig": 0.687,
          "goose": 0.1285
        }
      },
      "buildMs": {
        "dew": 11.4,
        "dew_cc": 24.3,
        "c": 131.5,
        "rust": 1751.6,
        "zig": 540.0,
        "goose": 528.5
      },
      "binKiB": {
        "dew": 210.2,
        "dew_cc": 115.8,
        "c": 1665.1,
        "rust": 2757.3,
        "zig": 1386.0,
        "goose": 2467.7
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
            "dew": 6830870,
            "dew_cc": 7178620,
            "c": 6477870,
            "rust": 6477370,
            "zig": 6475620,
            "goose": 11382992
          },
          "ratios": {
            "dew": 1.0545,
            "dew_cc": 1.1082,
            "c": 1.0,
            "rust": 0.9999,
            "zig": 0.9997,
            "goose": 1.7572
          }
        },
        {
          "name": "crc32",
          "variant": "optimized",
          "ns": {
            "dew": 2951310,
            "dew_cc": 4683496,
            "c": 2978247,
            "rust": 2627298,
            "zig": 2975498,
            "goose": 7620244
          },
          "ratios": {
            "dew": 0.991,
            "dew_cc": 1.5726,
            "c": 1.0,
            "rust": 0.8822,
            "zig": 0.9991,
            "goose": 2.5586
          }
        },
        {
          "name": "xxhash64",
          "variant": "idiomatic",
          "ns": {
            "dew": 2978435,
            "dew_cc": 2452289,
            "c": 2080105,
            "rust": 3546685,
            "zig": 1992320,
            "goose": 2080212
          },
          "ratios": {
            "dew": 1.4319,
            "dew_cc": 1.1789,
            "c": 1.0,
            "rust": 1.7051,
            "zig": 0.9578,
            "goose": 1.0001
          }
        },
        {
          "name": "xxhash64",
          "variant": "optimized",
          "ns": {
            "dew": 1161090,
            "dew_cc": 2801148,
            "c": 2188581,
            "rust": 1752186,
            "zig": 2210956,
            "goose": 2538348
          },
          "ratios": {
            "dew": 0.5305,
            "dew_cc": 1.2799,
            "c": 1.0,
            "rust": 0.8006,
            "zig": 1.0102,
            "goose": 1.1598
          }
        },
        {
          "name": "varint_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 5912495,
            "dew_cc": 5456121,
            "c": 4518622,
            "rust": 6583495,
            "zig": 4686622,
            "goose": 8273244
          },
          "ratios": {
            "dew": 1.3085,
            "dew_cc": 1.2075,
            "c": 1.0,
            "rust": 1.457,
            "zig": 1.0372,
            "goose": 1.8309
          }
        },
        {
          "name": "varint_codec",
          "variant": "optimized",
          "ns": {
            "dew": 9024994,
            "dew_cc": 8912744,
            "c": 7831494,
            "rust": 8229244,
            "zig": 7868245,
            "goose": 8229995
          },
          "ratios": {
            "dew": 1.1524,
            "dew_cc": 1.1381,
            "c": 1.0,
            "rust": 1.0508,
            "zig": 1.0047,
            "goose": 1.0509
          }
        },
        {
          "name": "utf8_count",
          "variant": "idiomatic",
          "ns": {
            "dew": 1869034,
            "dew_cc": 1792186,
            "c": 1668123,
            "rust": 1663561,
            "zig": 1665998,
            "goose": 1672092
          },
          "ratios": {
            "dew": 1.1204,
            "dew_cc": 1.0744,
            "c": 1.0,
            "rust": 0.9973,
            "zig": 0.9987,
            "goose": 1.0024
          }
        },
        {
          "name": "utf8_count",
          "variant": "optimized",
          "ns": {
            "dew": 1192978,
            "dew_cc": 1791311,
            "c": 1655582,
            "rust": 1663217,
            "zig": 4805080,
            "goose": 1016677
          },
          "ratios": {
            "dew": 0.7206,
            "dew_cc": 1.082,
            "c": 1.0,
            "rust": 1.0046,
            "zig": 2.9024,
            "goose": 0.6141
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.9957,
          "dew_cc": 1.1965,
          "c": 1.0,
          "rust": 1.0797,
          "zig": 1.1433,
          "goose": 1.2556
        },
        "idiomatic": {
          "dew": 1.2198,
          "dew_cc": 1.141,
          "c": 1.0,
          "rust": 1.2546,
          "zig": 0.9979,
          "goose": 1.3401
        },
        "optimized": {
          "dew": 0.8128,
          "dew_cc": 1.2547,
          "c": 1.0,
          "rust": 0.9292,
          "zig": 1.3098,
          "goose": 1.1764
        }
      },
      "buildMs": {
        "dew": 12.2,
        "dew_cc": 22.7,
        "c": 135.3,
        "rust": 1852.8,
        "zig": 545.2,
        "goose": 514.6
      },
      "binKiB": {
        "dew": 206.2,
        "dew_cc": 115.6,
        "c": 1672.3,
        "rust": 2775.3,
        "zig": 1372.0,
        "goose": 2470.6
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
            "dew": 3180810,
            "dew_cc": 4081664,
            "c": 3701080,
            "rust": 4758830,
            "zig": 3076685,
            "goose": 9007994
          },
          "ratios": {
            "dew": 0.8594,
            "dew_cc": 1.1028,
            "c": 1.0,
            "rust": 1.2858,
            "zig": 0.8313,
            "goose": 2.4339
          }
        },
        {
          "name": "knapsack_dp",
          "variant": "optimized",
          "ns": {
            "dew": 1673061,
            "dew_cc": 3138747,
            "c": 2947548,
            "rust": 4756080,
            "zig": 1426387,
            "goose": 6558120
          },
          "ratios": {
            "dew": 0.5676,
            "dew_cc": 1.0649,
            "c": 1.0,
            "rust": 1.6136,
            "zig": 0.4839,
            "goose": 2.2249
          }
        },
        {
          "name": "edit_distance",
          "variant": "idiomatic",
          "ns": {
            "dew": 3220060,
            "dew_cc": 3387622,
            "c": 4017080,
            "rust": 2809798,
            "zig": 3957080,
            "goose": 3941580
          },
          "ratios": {
            "dew": 0.8016,
            "dew_cc": 0.8433,
            "c": 1.0,
            "rust": 0.6995,
            "zig": 0.9851,
            "goose": 0.9812
          }
        },
        {
          "name": "edit_distance",
          "variant": "optimized",
          "ns": {
            "dew": 75518,
            "dew_cc": 105449,
            "c": 101120,
            "rust": 92703,
            "zig": 100838,
            "goose": 100282
          },
          "ratios": {
            "dew": 0.7468,
            "dew_cc": 1.0428,
            "c": 1.0,
            "rust": 0.9168,
            "zig": 0.9972,
            "goose": 0.9917
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "idiomatic",
          "ns": {
            "dew": 117359420,
            "dew_cc": 143940651,
            "c": 102829429,
            "rust": 103986678,
            "zig": 85619941,
            "goose": 93987435
          },
          "ratios": {
            "dew": 1.1413,
            "dew_cc": 1.3998,
            "c": 1.0,
            "rust": 1.0113,
            "zig": 0.8326,
            "goose": 0.914
          }
        },
        {
          "name": "nqueens_bt",
          "variant": "optimized",
          "ns": {
            "dew": 9225994,
            "dew_cc": 26510482,
            "c": 9979243,
            "rust": 9336244,
            "zig": 10200743,
            "goose": 750
          },
          "ratios": {
            "dew": 0.9245,
            "dew_cc": 2.6566,
            "c": 1.0,
            "rust": 0.9356,
            "zig": 1.0222,
            "goose": 0.0001
          }
        },
        {
          "name": "astar_grid",
          "variant": "idiomatic",
          "ns": {
            "dew": 11283492,
            "dew_cc": 10113493,
            "c": 7604995,
            "rust": 6021245,
            "zig": 7388245,
            "goose": 23483483
          },
          "ratios": {
            "dew": 1.4837,
            "dew_cc": 1.3298,
            "c": 1.0,
            "rust": 0.7917,
            "zig": 0.9715,
            "goose": 3.0879
          }
        },
        {
          "name": "astar_grid",
          "variant": "optimized",
          "ns": {
            "dew": 2834198,
            "dew_cc": 7539495,
            "c": 5585996,
            "rust": 5367621,
            "zig": 5603371,
            "goose": 15128739
          },
          "ratios": {
            "dew": 0.5074,
            "dew_cc": 1.3497,
            "c": 1.0,
            "rust": 0.9609,
            "zig": 1.0031,
            "goose": 2.7083
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8331,
          "dew_cc": 1.2729,
          "c": 1.0,
          "rust": 0.9946,
          "zig": 0.8699,
          "goose": 0.4843
        },
        "idiomatic": {
          "dew": 1.0393,
          "dew_cc": 1.1471,
          "c": 1.0,
          "rust": 0.9212,
          "zig": 0.9022,
          "goose": 1.6113
        },
        "optimized": {
          "dew": 0.6678,
          "dew_cc": 1.4126,
          "c": 1.0,
          "rust": 1.0739,
          "zig": 0.8387,
          "goose": 0.1456
        }
      },
      "buildMs": {
        "dew": 12.6,
        "dew_cc": 23.3,
        "c": 136.6,
        "rust": 1861.2,
        "zig": 641.9,
        "goose": 563.1
      },
      "binKiB": {
        "dew": 210.2,
        "dew_cc": 115.8,
        "c": 1680.2,
        "rust": 2763.4,
        "zig": 1403.9,
        "goose": 2489.7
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
            "dew": 13316241,
            "dew_cc": 10795243,
            "c": 10154493,
            "rust": 10092993,
            "zig": 9307993,
            "goose": 16374738
          },
          "ratios": {
            "dew": 1.3114,
            "dew_cc": 1.0631,
            "c": 1.0,
            "rust": 0.9939,
            "zig": 0.9166,
            "goose": 1.6126
          }
        },
        {
          "name": "huffman_codec",
          "variant": "optimized",
          "ns": {
            "dew": 1784070,
            "dew_cc": 3098060,
            "c": 2311873,
            "rust": 2308748,
            "zig": 2306623,
            "goose": 4582747
          },
          "ratios": {
            "dew": 0.7717,
            "dew_cc": 1.3401,
            "c": 1.0,
            "rust": 0.9986,
            "zig": 0.9977,
            "goose": 1.9823
          }
        },
        {
          "name": "hex_codec",
          "variant": "idiomatic",
          "ns": {
            "dew": 20587485,
            "dew_cc": 45077969,
            "c": 22855234,
            "rust": 21296235,
            "zig": 21381736,
            "goose": 15978989
          },
          "ratios": {
            "dew": 0.9008,
            "dew_cc": 1.9723,
            "c": 1.0,
            "rust": 0.9318,
            "zig": 0.9355,
            "goose": 0.6991
          }
        },
        {
          "name": "hex_codec",
          "variant": "optimized",
          "ns": {
            "dew": 3682914,
            "dew_cc": 12243992,
            "c": 9610493,
            "rust": 9238994,
            "zig": 9671244,
            "goose": 15719739
          },
          "ratios": {
            "dew": 0.3832,
            "dew_cc": 1.274,
            "c": 1.0,
            "rust": 0.9613,
            "zig": 1.0063,
            "goose": 1.6357
          }
        },
        {
          "name": "glob_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 1069965013,
            "dew_cc": 906113127,
            "c": 594432091,
            "rust": 926865612,
            "zig": 853678912,
            "goose": 1241663145
          },
          "ratios": {
            "dew": 1.8,
            "dew_cc": 1.5243,
            "c": 1.0,
            "rust": 1.5592,
            "zig": 1.4361,
            "goose": 2.0888
          }
        },
        {
          "name": "glob_match",
          "variant": "optimized",
          "ns": {
            "dew": 2856148,
            "dew_cc": 16631489,
            "c": 14497490,
            "rust": 10787243,
            "zig": 11880742,
            "goose": 14292240
          },
          "ratios": {
            "dew": 0.197,
            "dew_cc": 1.1472,
            "c": 1.0,
            "rust": 0.7441,
            "zig": 0.8195,
            "goose": 0.9858
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "idiomatic",
          "ns": {
            "dew": 27408981,
            "dew_cc": 25496483,
            "c": 22470735,
            "rust": 24289483,
            "zig": 23565484,
            "goose": 45643969
          },
          "ratios": {
            "dew": 1.2198,
            "dew_cc": 1.1347,
            "c": 1.0,
            "rust": 1.0809,
            "zig": 1.0487,
            "goose": 2.0313
          }
        },
        {
          "name": "ip_cidr_match",
          "variant": "optimized",
          "ns": {
            "dew": 3183581,
            "dew_cc": 3423872,
            "c": 3679122,
            "rust": 3582247,
            "zig": 3413872,
            "goose": 4569497
          },
          "ratios": {
            "dew": 0.8653,
            "dew_cc": 0.9306,
            "c": 1.0,
            "rust": 0.9737,
            "zig": 0.9279,
            "goose": 1.242
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.7755,
          "dew_cc": 1.2663,
          "c": 1.0,
          "rust": 1.0103,
          "zig": 0.9982,
          "goose": 1.4448
        },
        "idiomatic": {
          "dew": 1.269,
          "dew_cc": 1.38,
          "c": 1.0,
          "rust": 1.1178,
          "zig": 1.066,
          "goose": 1.4789
        },
        "optimized": {
          "dew": 0.4738,
          "dew_cc": 1.1619,
          "c": 1.0,
          "rust": 0.9132,
          "zig": 0.9348,
          "goose": 1.4116
        }
      },
      "buildMs": {
        "dew": 16.6,
        "dew_cc": 24.0,
        "c": 189.7,
        "rust": 2014.3,
        "zig": 628.2,
        "goose": 891.4
      },
      "binKiB": {
        "dew": 250.2,
        "dew_cc": 116.2,
        "c": 1675.3,
        "rust": 2791.3,
        "zig": 1437.2,
        "goose": 2588.5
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
            "dew": 12950991,
            "dew_cc": 15577739,
            "c": 11108993,
            "rust": 11159492,
            "zig": 30185980,
            "goose": 51038465
          },
          "ratios": {
            "dew": 1.1658,
            "dew_cc": 1.4023,
            "c": 1.0,
            "rust": 1.0045,
            "zig": 2.7173,
            "goose": 4.5943
          }
        },
        {
          "name": "convex_hull",
          "variant": "optimized",
          "ns": {
            "dew": 1530998,
            "dew_cc": 2044605,
            "c": 2271665,
            "rust": 2307623,
            "zig": 2663348,
            "goose": 3847914
          },
          "ratios": {
            "dew": 0.674,
            "dew_cc": 0.9,
            "c": 1.0,
            "rust": 1.0158,
            "zig": 1.1724,
            "goose": 1.6939
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "idiomatic",
          "ns": {
            "dew": 10177243,
            "dew_cc": 14695740,
            "c": 11214992,
            "rust": 12069742,
            "zig": 10085743,
            "goose": 23912483
          },
          "ratios": {
            "dew": 0.9075,
            "dew_cc": 1.3104,
            "c": 1.0,
            "rust": 1.0762,
            "zig": 0.8993,
            "goose": 2.1322
          }
        },
        {
          "name": "aabb_broadphase",
          "variant": "optimized",
          "ns": {
            "dew": 220472,
            "dew_cc": 514520,
            "c": 444212,
            "rust": 312779,
            "zig": 418687,
            "goose": 535206
          },
          "ratios": {
            "dew": 0.4963,
            "dew_cc": 1.1583,
            "c": 1.0,
            "rust": 0.7041,
            "zig": 0.9425,
            "goose": 1.2048
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "idiomatic",
          "ns": {
            "dew": 599105838,
            "dew_cc": 326121526,
            "c": 281106557,
            "rust": 301982293,
            "zig": 271465563,
            "goose": 434230951
          },
          "ratios": {
            "dew": 2.1312,
            "dew_cc": 1.1601,
            "c": 1.0,
            "rust": 1.0743,
            "zig": 0.9657,
            "goose": 1.5447
          }
        },
        {
          "name": "kdtree_nn",
          "variant": "optimized",
          "ns": {
            "dew": 4088747,
            "dew_cc": 8213494,
            "c": 7436745,
            "rust": 8278744,
            "zig": 7335745,
            "goose": 10667743
          },
          "ratios": {
            "dew": 0.5498,
            "dew_cc": 1.1044,
            "c": 1.0,
            "rust": 1.1132,
            "zig": 0.9864,
            "goose": 1.4345
          }
        },
        {
          "name": "triangle_raster",
          "variant": "idiomatic",
          "ns": {
            "dew": 12224741,
            "dew_cc": 14162240,
            "c": 11234993,
            "rust": 12719241,
            "zig": 12147992,
            "goose": 18968987
          },
          "ratios": {
            "dew": 1.0881,
            "dew_cc": 1.2605,
            "c": 1.0,
            "rust": 1.1321,
            "zig": 1.0813,
            "goose": 1.6884
          }
        },
        {
          "name": "triangle_raster",
          "variant": "optimized",
          "ns": {
            "dew": 7517995,
            "dew_cc": 13072991,
            "c": 11304742,
            "rust": 12713991,
            "zig": 32099478,
            "goose": 37316724
          },
          "ratios": {
            "dew": 0.665,
            "dew_cc": 1.1564,
            "c": 1.0,
            "rust": 1.1247,
            "zig": 2.8395,
            "goose": 3.301
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8603,
          "dew_cc": 1.1727,
          "c": 1.0,
          "rust": 1.0206,
          "zig": 1.2948,
          "goose": 1.991
        },
        "idiomatic": {
          "dew": 1.2515,
          "dew_cc": 1.2803,
          "c": 1.0,
          "rust": 1.0708,
          "zig": 1.2639,
          "goose": 2.2482
        },
        "optimized": {
          "dew": 0.5914,
          "dew_cc": 1.0742,
          "c": 1.0,
          "rust": 0.9728,
          "zig": 1.3264,
          "goose": 1.7631
        }
      },
      "buildMs": {
        "dew": 29.9,
        "dew_cc": 24.4,
        "c": 171.3,
        "rust": 1855.9,
        "zig": 9124.1,
        "goose": 683.9
      },
      "binKiB": {
        "dew": 322.2,
        "dew_cc": 115.6,
        "c": 1677.2,
        "rust": 2783.0,
        "zig": 5435.8,
        "goose": 2547.0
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
            "dew": 12749991,
            "dew_cc": 17193738,
            "c": 11343492,
            "rust": 12796741,
            "zig": 11345242,
            "goose": 35224976
          },
          "ratios": {
            "dew": 1.124,
            "dew_cc": 1.5157,
            "c": 1.0,
            "rust": 1.1281,
            "zig": 1.0002,
            "goose": 3.1053
          }
        },
        {
          "name": "bigint_mul",
          "variant": "optimized",
          "ns": {
            "dew": 4713163,
            "dew_cc": 9295743,
            "c": 5675746,
            "rust": 5066996,
            "zig": 5684371,
            "goose": 40997721
          },
          "ratios": {
            "dew": 0.8304,
            "dew_cc": 1.6378,
            "c": 1.0,
            "rust": 0.8927,
            "zig": 1.0015,
            "goose": 7.2233
          }
        },
        {
          "name": "game_of_life",
          "variant": "idiomatic",
          "ns": {
            "dew": 103596429,
            "dew_cc": 164649136,
            "c": 120240417,
            "rust": 161328139,
            "zig": 104970178,
            "goose": 108095925
          },
          "ratios": {
            "dew": 0.8616,
            "dew_cc": 1.3693,
            "c": 1.0,
            "rust": 1.3417,
            "zig": 0.873,
            "goose": 0.899
          }
        },
        {
          "name": "game_of_life",
          "variant": "optimized",
          "ns": {
            "dew": 2385123,
            "dew_cc": 2443998,
            "c": 2525998,
            "rust": 1935248,
            "zig": 2525448,
            "goose": 4412330
          },
          "ratios": {
            "dew": 0.9442,
            "dew_cc": 0.9675,
            "c": 1.0,
            "rust": 0.7661,
            "zig": 0.9998,
            "goose": 1.7468
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "idiomatic",
          "ns": {
            "dew": 138715904,
            "dew_cc": 113078922,
            "c": 109584425,
            "rust": 138629655,
            "zig": 126433913,
            "goose": 384592485
          },
          "ratios": {
            "dew": 1.2658,
            "dew_cc": 1.0319,
            "c": 1.0,
            "rust": 1.265,
            "zig": 1.1538,
            "goose": 3.5096
          }
        },
        {
          "name": "sparse_spmv",
          "variant": "optimized",
          "ns": {
            "dew": 7862994,
            "dew_cc": 35921475,
            "c": 34561476,
            "rust": 138512405,
            "zig": 32890977,
            "goose": 122108416
          },
          "ratios": {
            "dew": 0.2275,
            "dew_cc": 1.0394,
            "c": 1.0,
            "rust": 4.0077,
            "zig": 0.9517,
            "goose": 3.5331
          }
        },
        {
          "name": "bloom_filter",
          "variant": "idiomatic",
          "ns": {
            "dew": 10648493,
            "dew_cc": 12470491,
            "c": 6985370,
            "rust": 6757120,
            "zig": 6751745,
            "goose": 14260490
          },
          "ratios": {
            "dew": 1.5244,
            "dew_cc": 1.7852,
            "c": 1.0,
            "rust": 0.9673,
            "zig": 0.9666,
            "goose": 2.0415
          }
        },
        {
          "name": "bloom_filter",
          "variant": "optimized",
          "ns": {
            "dew": 7275495,
            "dew_cc": 10241743,
            "c": 5827246,
            "rust": 4460080,
            "zig": 5557246,
            "goose": 22702734
          },
          "ratios": {
            "dew": 1.2485,
            "dew_cc": 1.7576,
            "c": 1.0,
            "rust": 0.7654,
            "zig": 0.9537,
            "goose": 3.896
          }
        }
      ],
      "geomean": {
        "all": {
          "dew": 0.8962,
          "dew_cc": 1.3505,
          "c": 1.0,
          "rust": 1.1849,
          "zig": 0.9848,
          "goose": 2.7708
        },
        "idiomatic": {
          "dew": 1.1692,
          "dew_cc": 1.3983,
          "c": 1.0,
          "rust": 1.1666,
          "zig": 0.9934,
          "goose": 2.1148
        },
        "optimized": {
          "dew": 0.687,
          "dew_cc": 1.3044,
          "c": 1.0,
          "rust": 1.2035,
          "zig": 0.9764,
          "goose": 3.6302
        }
      },
      "buildMs": {
        "dew": 13.0,
        "dew_cc": 27.9,
        "c": 168.7,
        "rust": 1797.1,
        "zig": 617.8,
        "goose": 435.1
      },
      "binKiB": {
        "dew": 226.2,
        "dew_cc": 119.8,
        "c": 1693.7,
        "rust": 2767.6,
        "zig": 1431.5,
        "goose": 2479.6
      }
    }
  ]
};

export const BENCHMARK_DATASETS: Record<BenchArch, BenchmarkDataset> = {
  x86_64: BENCHMARKS,
  aarch64: BENCHMARKS_AARCH64,
  riscv64: BENCHMARKS_RISCV64,
};
