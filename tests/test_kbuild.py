# SPDX-License-Identifier: LGPL-2.1-or-later
#
# Copyright (C) 2024 Collabora Limited
# Author: Ricardo Cañuelo <ricardo.canuelo@collabora.com>

import os
import json
import pytest

import tests.setup
from logspec.errors.kbuild import find_kbuild_error
from logspec.main import load_parser_and_parse_log, format_data_output


LOG_DIR = 'tests/logs/kbuild'


@pytest.mark.parametrize('log_file, parser_id, expected', [
    # Compiler error in a .c source file.
    #
    # Example:
    #
    # drivers/gpu/drm/nouveau/nvkm/subdev/gsp/r535.c: In function ‘build_registry’:
    # drivers/gpu/drm/nouveau/nvkm/subdev/gsp/r535.c:1266:3: error: label at end of compound statement
    #   1266 |   default:
    #        |   ^~~~~~~
    # make[6]: *** [scripts/Makefile.build:244: drivers/gpu/drm/nouveau/nvkm/subdev/gsp/r535.o] Error 1
    ('kbuild_001.log',
     'kbuild',
     {
         'errors': [
             {
                 "error_summary": "label at end of compound statement",
                 'error_type' : "kbuild.compiler.error",
                 'line_no'   : "1266",
                 'position'   : "3",
                 'script'     : "scripts/Makefile.build:244",
                 'src_file'   : "drivers/gpu/drm/nouveau/nvkm/subdev/gsp/r535.c",
                 'target'     : "drivers/gpu/drm/nouveau/nvkm/subdev/gsp/r535.o",
             },
         ],
     }),

    # Kbuild/Make error
    #
    # Example:
    #
    # *** The present kernel configuration has modules disabled.
    # *** To use the module feature, please run "make menuconfig" etc.
    # *** to enable CONFIG_MODULES.
    # ***
    # make: *** [Makefile:1953: modules] Error 1
    ('kbuild_002.log',
     'kbuild',
     {
         'errors': [
             {
                 "error_summary": "The present kernel configuration has modules disabled. To use the module feature, please run \"make menuconfig\" etc. to enable CONFIG_MODULES.",
                 'error_type'  : "kbuild.make",
                 'script'      : "Makefile:1953",
                 'target'      : "modules",
             },
         ],
     }),

    # Kbuild modpost error.
    #
    # Example:
    #
    # ERROR: modpost: module binfmt_misc uses symbol d_drop from namespace ANDROID_GKI_VFS_EXPORT_ONLY, but does not import it.
    # ERROR: modpost: module binfmt_misc uses symbol dentry_open from namespace ANDROID_GKI_VFS_EXPORT_ONLY, but does not import it.
    # make[2]: *** [scripts/Makefile.modpost:211: Module.symvers] Error 1
    ('kbuild_003.log',
     'kbuild',
     {
         'errors': [
             {
                 "error_summary": "module binfmt_misc uses symbol d_drop from namespace ANDROID_GKI_VFS_EXPORT_ONLY, but does not import it. module binfmt_misc uses symbol dentry_open from namespace ANDROID_GKI_VFS_EXPORT_ONLY, but does not import it.",
                 'error_type'  : "kbuild.modpost",
                 'script'      : "scripts/Makefile.modpost:211",
                 'target'      : "Module.symvers",
             },
         ],
     }),

    # vmlinux linking error.
    #
    # Example:
    #
    # arm-linux-gnueabihf-ld: kernel/rcu/update.o: in function `rcu_trc_cmpxchg_need_qs':
    # update.c:(.text+0x318): undefined reference to `__bad_cmpxchg'
    # arm-linux-gnueabihf-ld: kernel/rcu/update.o: in function `rcu_read_unlock_trace_special':
    # update.c:(.text+0x3ec): undefined reference to `__bad_cmpxchg'
    # arm-linux-gnueabihf-ld: kernel/rcu/update.o: in function `trc_read_check_handler':
    # update.c:(.text+0x480): undefined reference to `__bad_cmpxchg'
    # arm-linux-gnueabihf-ld: kernel/rcu/update.o: in function `trc_inspect_reader':
    # update.c:(.text+0x1568): undefined reference to `__bad_cmpxchg'
    # arm-linux-gnueabihf-ld: update.c:(.text+0x1598): undefined reference to `__bad_cmpxchg'
    # arm-linux-gnueabihf-ld: kernel/rcu/update.o:update.c:(.text+0x1d10): more undefined references to `__bad_cmpxchg' follow
    # make[2]: *** [scripts/Makefile.vmlinux:34: vmlinux] Error 1
    ('kbuild_004.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "more undefined references to `__bad_cmpxchg' follow",
                 "error_type": "kbuild.compiler.linker_error",
                 "location": "(.text+0x1d10)",
                 "script": "arm-linux-gnueabihf-ld",
                 "src_file": "kernel/rcu/update.c",
                 "target": "kernel/rcu/update"
             },
         ],
     }),

    # Make error: No rule to make target.
    #
    # Example:
    #
    # make: *** No rule to make target 'Image'.  Stop.
    ('kbuild_005.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "No rule to make target 'Image'.  Stop.",
                 "error_type": "kbuild.unknown",
             },
         ],
     }),

    # Kbuild error: Can't find default configuration
    #
    # Example:
    #
    # ***
    # *** Can't find default configuration "arch/riscv/configs/nommu_k210_defconfig"!
    # ***
    # make[1]: *** [scripts/kconfig/Makefile:104: nommu_k210_defconfig] Error 1
    ('kbuild_006.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "Can't find default configuration \"arch/riscv/configs/nommu_k210_defconfig\"!",
                 "error_type": "kbuild.other",
                 "script": "scripts/kconfig/Makefile:104",
                 "target": "nommu_k210_defconfig",
             },
         ],
     }),

    # Compiler error: Error in included file compiling C source to assembler.
    #
    # Example:
    #
    # In file included from ./arch/arm/include/asm/atomic.h:16,
    #                  from ./include/linux/atomic.h:7,
    #                  from ./include/asm-generic/bitops/lock.h:5,
    #                  from ./arch/arm/include/asm/bitops.h:245,
    #                  from ./include/linux/bitops.h:63,
    #                  from ./include/linux/log2.h:12,
    #                  from kernel/bounds.c:13:
    # ./arch/arm/include/asm/cmpxchg.h: In function ‘__cmpxchg’:
    # ./arch/arm/include/asm/cmpxchg.h:167:12: error: implicit declaration of function ‘cmpxchg_emu_u8’ [-Werror=implicit-function-declaration]
    #   167 |   oldval = cmpxchg_emu_u8((volatile u8 *)ptr, old, new);
    #       |            ^~~~~~~~~~~~~~
    # cc1: some warnings being treated as errors
    # make[2]: *** [scripts/Makefile.build:117: kernel/bounds.s] Error 1
    ('kbuild_007.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "./arch/arm/include/asm/cmpxchg.h:167:12: error: implicit declaration of function ‘cmpxchg_emu_u8’ [-Werror=implicit-function-declaration]",
                 "error_type": "kbuild.compiler.error",
                 "location": "13",
                 "script": "scripts/Makefile.build:117",
                 "src_file": "kernel/bounds.c",
                 "target": "kernel/bounds.s",
             },
         ],
     }),

    # Compiler error:
    #
    #  drivers/gpu/drm/amd/amdgpu/../display/dc/link/link_factory.c: In function ‘construct_phy’:
    #  drivers/gpu/drm/amd/amdgpu/../display/dc/link/link_factory.c:743:1: error: the frame size of 1040 bytes is larger than 1024 bytes [-Werror=frame-larger-than=]
    #    743 | }
    #        | ^
    #  cc1: all warnings being treated as errors
    #  make[6]: *** [scripts/Makefile.build:244: drivers/gpu/drm/amd/amdgpu/../display/dc/link/link_factory.o] Error 1
    ('kbuild_008.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "the frame size of 1040 bytes is larger than 1024 bytes [-Werror=frame-larger-than=]",
                 "error_type": "kbuild.compiler.error",
                 "line_no": "743",
                 "position": "1",
                 "script": "scripts/Makefile.build:244",
                 "src_file": "drivers/gpu/drm/amd/amdgpu/../display/dc/link/link_factory.c",
                 "target": "drivers/gpu/drm/amd/amdgpu/../display/dc/link/link_factory.o",
             },
         ],
     }),

    # Make error: No rule to make target.
    #
    # Example:
    #
    # make: *** No rule to make target 'tools/build/Makefile.feature'.  Stop.
    ('kbuild_009.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "No rule to make target 'tools/build/Makefile.feature'.  Stop.",
                 "error_type": "kbuild.unknown",
             },
         ],
     }),

    # Compiler warning: warning in an included file.
    #
    # Example:
    #
    # In file included from ./arch/arm64/include/asm/pgtable-hwdef.h:8,
    #                  from ./arch/arm64/include/asm/processor.h:34,
    #                  from ./arch/arm64/include/asm/elf.h:118,
    #                  from ./include/linux/elf.h:5,
    #                  from ./include/linux/elfnote.h:62,
    #                  from arch/arm64/kernel/vdso32/note.c:11:
    # ./arch/arm64/include/asm/memory.h: In function ‘__tag_set’:
    # ./arch/arm64/include/asm/memory.h:238:15: warning: cast from pointer to integer of different size [-Wpointer-to-int-cast]
    #   238 |  u64 __addr = (u64)addr & ~__tag_shifted(0xff);
    #       |               ^
    # make[1]: *** [arch/arm64/kernel/vdso32/Makefile:164: arch/arm64/kernel/vdso32/note.o] Error 1
    ('kbuild_010.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "./arch/arm64/include/asm/memory.h:238:15: warning: cast from pointer to integer of different size [-Wpointer-to-int-cast]",
                 "error_type": "kbuild.compiler.warning",
                 "location": "11",
                 "script": "arch/arm64/kernel/vdso32/Makefile:164",
                 "src_file": "arch/arm64/kernel/vdso32/note.c",
                 "target": "arch/arm64/kernel/vdso32/note.o",
             },
         ],
     }),

    # Error linking an object file.
    #
    # Example:
    #
    #   LD      vmlinux.o
    # arm-linux-gnueabihf-ld: drivers/firmware/efi/efi-init.o: in function `.LANCHOR1':
    # efi-init.c:(.data+0x0): multiple definition of `screen_info'; arch/arm/kernel/setup.o:setup.c:(.data+0x12c): first defined here
    # make[2]: *** [scripts/Makefile.vmlinux_o:62: vmlinux.o] Error 1
    ('kbuild_011.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "multiple definition of `screen_info'; arch/arm/kernel/setup.o:setup.c:(.data+0x12c): first defined here",
                 "error_type": "kbuild.compiler.linker_error",
                 "location": "(.data+0x0)",
                 "script": "scripts/Makefile.vmlinux_o:62",
                 "src_file": "drivers/firmware/efi/efi-init.c",
                 "target": "vmlinux.o",
             },
         ],
     }),

    # Error linking an object file.
    #
    # Example:
    #
    # dirty_log_test.c: In function ‘run_test’:
    # dirty_log_test.c:775:9: warning: implicit declaration of function ‘TEST_ASSERT_EQ’; did you mean ‘GUEST_ASSERT_EQ’? [-Wimplicit-function-declaration]
    #   775 |         TEST_ASSERT_EQ(sem_val, 0);
    #       |         ^~~~~~~~~~~~~~
    #       |         GUEST_ASSERT_EQ
    # /usr/bin/ld: /tmp/ccrMUH8t.o: in function `run_test':
    # /tmp/kci/linux/tools/testing/selftests/kvm/dirty_log_test.c:775: undefined reference to `TEST_ASSERT_EQ'
    # /usr/bin/ld: /tmp/kci/linux/tools/testing/selftests/kvm/dirty_log_test.c:777: undefined reference to `TEST_ASSERT_EQ'
    # collect2: error: ld returned 1 exit status
    # make[2]: *** [../lib.mk:155: /tmp/kci/linux/tools/testing/selftests/kvm/dirty_log_test] Error 1
    ('kbuild_012.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "undefined reference to `TEST_ASSERT_EQ'",
                 "error_type": "kbuild.compiler.linker_error",
                 "location": "777",
                 "script": "../lib.mk:155",
                 "src_file": "/tmp/kci/linux/tools/testing/selftests/kvm/dirty_log_test.c",
                 "target": "/tmp/kci/linux/tools/testing/selftests/kvm/dirty_log_test",
             },
         ],
     }),


    # Compiler cmdline options error.
    #
    # Example:
    #
    # clang --target=aarch64-linux-gnu -fintegrated-as -Werror=unknown-warning-option -Werror=ignored-optimization-argument -Werror=option-ignored -Werror=unused-command-line-argument --target=aarch64-linux-gnu -fintegrated-as -Wall -Wno-nonnull -D_GNU_SOURCE   -Wl,-z,max-page-size=0x1000 -pie -static load_address.c -o /tmp/kci/linux/tools/testing/selftests/exec/load_address_4096
    # clang: error: argument unused during compilation: '-pie' [-Werror,-Wunused-command-line-argument]
    # make[3]: *** [Makefile:32: /tmp/kci/linux/tools/testing/selftests/exec/load_address_4096] Error 1
    ('kbuild_013.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "clang: error: argument unused during compilation: '-pie' [-Werror,-Wunused-command-line-argument]",
                 "error_type": "kbuild.other",
                 "script": "Makefile:32",
                 "target": "/tmp/kci/linux/tools/testing/selftests/exec/load_address_4096",
             },
         ],
     }),

    # Header file not found.
    #
    # Example:
    #
    # In file included from mixer-test.c:13:
    # /usr/include/stdio.h:27:10: fatal error: bits/libc-header-start.h: No such file or directory
    #    27 | #include <bits/libc-header-start.h>
    #       |          ^~~~~~~~~~~~~~~~~~~~~~~~~~
    # compilation terminated.
    # make[2]: *** [../lib.mk:155: /tmp/kci/linux/tools/testing/selftests/alsa/mixer-test] Error 1
    ('kbuild_014.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "/usr/include/stdio.h:27:10: fatal error: bits/libc-header-start.h: No such file or directory",
                 "error_type": "kbuild.compiler.error",
                 "location": "13",
                 "script": "../lib.mk:155",
                 "src_file": "/tmp/kci/linux/tools/testing/selftests/alsa/mixer-test.c",
                 "target": "/tmp/kci/linux/tools/testing/selftests/alsa/mixer-test",
             },
         ],
     }),

    # Compiler (clang) cmdline options error.
    #
    # Example:
    #
    # clang -Wall -pthread     test_memcontrol.c cgroup_util.c ../clone3/clone3_selftests.h  -o /tmp/kci/linux/tools/testing/selftests/cgroup/test_memcontrol
    # clang: error: cannot specify -o when generating multiple output files
    # make[2]: Leaving directory '/tmp/kci/linux/tools/testing/selftests/cgroup'
    # make[2]: *** [../lib.mk:151: /tmp/kci/linux/tools/testing/selftests/cgroup/test_memcontrol] Error 1
    ('kbuild_015.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "clang: error: cannot specify -o when generating multiple output files",
                 "error_type": "kbuild.other",
                 "script": "../lib.mk:151",
                 "target": "/tmp/kci/linux/tools/testing/selftests/cgroup/test_memcontrol",
             },
         ],
     }),

    # Compiler linker error: undefined reference to a symbol.
    #
    # Example:
    #
    # arm-linux-gnueabihf-ld: arch/arm/boot/compressed/atags_to_fdt.o: in function `atags_to_fdt':
    # atags_to_fdt.c:(.text.atags_to_fdt+0x18): undefined reference to `stackleak_track_stack'
    # make[3]: *** [arch/arm/boot/compressed/Makefile:152: arch/arm/boot/compressed/vmlinux] Error 1
    # make[2]: *** [arch/arm/boot/Makefile:57: arch/arm/boot/compressed/vmlinux] Error 2
    # make[1]: *** [arch/arm/Makefile:300: zImage] Error 2
    # make: *** [Makefile:242: __sub-make] Error 2
    ('kbuild_016.log',
     'kbuild',
     {
        "errors": [
            {
                "error_summary": "undefined reference to `stackleak_track_stack'",
                "error_type": "kbuild.compiler.linker_error",
                "location": "(.text.atags_to_fdt+0x18)",
                "script": "arm-linux-gnueabihf-ld",
                "src_file": "arch/arm/boot/compressed/atags_to_fdt.c",
                "target": "arch/arm/boot/compressed/atags_to_fdt"
            },
        ],
     }),

    # Modpost error: Section mismatches detected.
    #
    # Example:
    #
    # FATAL: modpost: Section mismatches detected.
    # Set CONFIG_SECTION_MISMATCH_WARN_ONLY=y to allow them.
    # make[1]: *** [scripts/Makefile.modpost:66: __modpost] Error 1
    # make: *** [Makefile:1192: vmlinux] Error 2
    ('kbuild_017.log',
     'kbuild',
     {
        "errors": [
            {
                "error_summary": "Section mismatches detected.",
                "error_type": "kbuild.modpost",
                "script": "scripts/Makefile.modpost:66",
                "target": "__modpost"
            },
        ],
     }),

    # Compiler error in a file with timestamps should not include them in the summary
    #
    # 00:00:14 In file included from ./include/uapi/linux/posix_types.h:5,
    # 00:00:14                  from ./include/uapi/linux/types.h:14,
    # 00:00:14                  from ./include/linux/types.h:6,
    # 00:00:14                  from arch/x86/realmode/rm/wakeup.h:11,
    # 00:00:14                  from arch/x86/realmode/rm/wakemain.c:2:
    # 00:00:14 ./include/linux/stddef.h:11:9: error: cannot use keyword ‘false’ as enumeration constant
    # 00:00:14    11 |         false   = 0,
    # 00:00:14       |         ^~~~~
    # 00:00:14 ./include/linux/stddef.h:11:9: note: ‘false’ is a keyword with ‘-std=c23’ onwards
    # 00:00:14 ./include/linux/types.h:30:33: error: ‘bool’ cannot be defined via ‘typedef’
    # 00:00:14    30 | typedef _Bool                   bool;
    # 00:00:14       |                                 ^~~~
    # 00:00:14 ./include/linux/types.h:30:33: note: ‘bool’ is a keyword with ‘-std=c23’ onwards
    # 00:00:14 ./include/linux/types.h:30:1: warning: useless type name in empty declaration
    # 00:00:14    30 | typedef _Bool                   bool;
    # 00:00:14       | ^~~~~~~
    # 00:00:14 make[5]: *** [scripts/Makefile.build:289: arch/x86/realmode/rm/wakemain.o] Error 1
    (
        'kbuild_018.log',
        'kbuild',
        {
            "errors": [
                {
                    "error_summary": "./include/linux/stddef.h:11:9: error: cannot use keyword ‘false’ as enumeration constant",
                    "error_type": "kbuild.compiler.error",
                    "location": "2",
                    "script": "scripts/Makefile.build:289",
                    "src_file": "arch/x86/realmode/rm/wakemain.c",
                    "target": "arch/x86/realmode/rm/wakemain.o"
                }
            ]
        },
    ),

    # vmlinux.unstripped linking error with intermediate .tmp_vmlinux1 target.
    # This test verifies that the error block detection correctly identifies
    # the LD .tmp_vmlinux1 command as the start of the error block, not
    # other lines containing "vmlinux" such as .vmlinux.export.c references.
    #
    # Example:
    #
    #   LD      .tmp_vmlinux1
    # ld: .vmlinux.export.o: in function `__ksymtab___builtin_memcmp':
    # .vmlinux.export.c:(___ksymtab+__builtin_memcmp+0x0): undefined reference to `__builtin_memcmp'
    # make[2]: *** [scripts/Makefile.vmlinux:72: vmlinux.unstripped] Error 1
    ('kbuild_019.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "undefined reference to `__builtin_memcmp'",
                 "error_type": "kbuild.compiler.linker_error",
                 "location": "(___ksymtab+__builtin_memcmp+0x0)",
                 "script": "scripts/Makefile.vmlinux:72",
                 "src_file": ".vmlinux.export.c",
                 "target": "vmlinux.unstripped"
             }
         ]
     }),

    # Device Tree Compiler lexical error.  The source file named by DTC may
    # differ from the .dtb target reported by Make.
    #
    # Example:
    #
    # Lexical error: /tmp/kci/linux/arch/arm64/boot/dts/qcom/purwa.dtsi:169.14-35 Unexpected 'VIDEO_CC_MVS0_BSE_CLK'
    # FATAL ERROR: Syntax error parsing input tree
    # make[4]: *** [/tmp/kci/linux/scripts/Makefile.dtbs:140: arch/arm64/boot/dts/qcom/purwa-iot-evk.dtb] Error 1
    ('kbuild_020.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "Lexical error: Unexpected 'VIDEO_CC_MVS0_BSE_CLK'",
                 "error_type": "kbuild.dtc.lexical_error",
                 "location": "169.14-35",
                 "script": "/tmp/kci/linux/scripts/Makefile.dtbs:140",
                 "src_file": "/tmp/kci/linux/arch/arm64/boot/dts/qcom/purwa.dtsi",
                 "target": "arch/arm64/boot/dts/qcom/purwa-iot-evk.dtb"
             }
         ]
     }),

    # Standard DTC parser error.  Older Makefile.lib-based DTB builds use the
    # same source diagnostic format as current Makefile.dtbs builds.
    ('kbuild_021.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "Error: syntax error",
                 "error_type": "kbuild.dtc.error",
                 "location": "313.15-16",
                 "script": "scripts/Makefile.lib:314",
                 "src_file": "../arch/arm64/boot/dts/intel/socfpga_agilex.dtsi",
                 "target": "arch/arm64/boot/dts/intel/socfpga_agilex_socdk.dtb"
             }
         ]
     }),

    # A DTC semantic check error has a different prefix and terminates with
    # "ERROR: Input tree has errors" rather than "FATAL ERROR".
    ('kbuild_022.log',
     'kbuild',
     {
         "errors": [
             {
                 "check": "phandle_references",
                 "error_summary": "/soc@0/pci@1c00000: Reference to non-existent node or label \"pcie_smmu\"",
                 "error_type": "kbuild.dtc.check_error",
                 "location": "714.22-851.5",
                 "script": "scripts/Makefile.dtbs:131",
                 "src_file": "arch/arm64/boot/dts/qcom/qcs8300.dtsi",
                 "target": "arch/arm64/boot/dts/qcom/qcs8300-ride.dtb"
             }
         ]
     }),

    # DTC check errors also occur while compiling overlays.
    ('kbuild_023.log',
     'kbuild',
     {
         "errors": [
             {
                 "check": "duplicate_label",
                 "error_summary": "/fragment@200/__overlay__/pca@70/i2c@1/cef168@d: Duplicate label 'vcm_node'",
                 "error_type": "kbuild.dtc.check_error",
                 "location": "26.20-31.3",
                 "script": "scripts/Makefile.dtbs:142",
                 "src_file": "arch/arm64/boot/dts/overlays/imx477_378.dtsi",
                 "target": "arch/arm64/boot/dts/overlays/camera-mux-2port.dtbo"
             }
         ]
     }),

    # Some DTC failures only emit a fatal diagnostic without a source
    # location, for example when an input file cannot be opened.
    ('kbuild_024.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_summary": "Couldn't open \"arch/arm64/boot/dts/qcom/missing.dtsi\": No such file or directory",
                 "error_type": "kbuild.dtc.fatal_error",
                 "script": "scripts/Makefile.dtbs:142",
                 "src_file": "arch/arm64/boot/dts/qcom/missing.dtsi",
                 "target": "arch/arm64/boot/dts/qcom/example.dtb"
             }
         ]
     }),

    # Generic generated-header failure without an earlier target occurrence.
    ('kbuild_025.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_type": "kbuild.other",
                 "script": "/tmp/kci/linux/arch/x86/Makefile:269",
                 "target": "arch/x86/include/generated/asm/cpufeaturemasks.h"
             }
         ]
     }),

    # Generic diagnostic containing the complete target path.
    ('kbuild_026.log',
     'kbuild',
     {
         "errors": [
             {
                 "error_type": "kbuild.other",
                 "script": "Makefile:21",
                 "target": "/tmp/kci/artifacts/build/kselftest/arm64/signal/fake_sigreturn_bad_magic"
             }
         ]
     })
])
def test_kbuild(log_file, parser_id, expected):
    log_file = os.path.join(LOG_DIR, log_file)
    parsed_data = load_parser_and_parse_log(log_file, parser_id, tests.setup.PARSER_DEFS_FILE)
    expected_as_str = json.dumps(expected, indent=4, sort_keys=True, ensure_ascii=False)
    parsed_data_as_str = format_data_output(parsed_data)
    assert expected_as_str == parsed_data_as_str


def test_kbuild_dtc_report():
    log_file = os.path.join(LOG_DIR, 'kbuild_020.log')
    parsed_data = load_parser_and_parse_log(
        log_file, 'kbuild', tests.setup.PARSER_DEFS_FILE
    )

    assert parsed_data['errors'][0]._report == (
        "Lexical error: /tmp/kci/linux/arch/arm64/boot/dts/qcom/purwa.dtsi:"
        "169.14-35 Unexpected 'VIDEO_CC_MVS0_BSE_CLK'\n"
        "FATAL ERROR: Syntax error parsing input tree\n"
    )


def test_kbuild_dtc_check_report():
    log_file = os.path.join(LOG_DIR, 'kbuild_022.log')
    parsed_data = load_parser_and_parse_log(
        log_file, 'kbuild', tests.setup.PARSER_DEFS_FILE
    )

    assert parsed_data['errors'][0]._report == (
        "arch/arm64/boot/dts/qcom/qcs8300.dtsi:714.22-851.5: "
        "ERROR (phandle_references): /soc@0/pci@1c00000: Reference to "
        "non-existent node or label \"pcie_smmu\"\n"
        "  also defined at arch/arm64/boot/dts/qcom/qcs8300-ride.dts:"
        "288.8-296.3\n"
        "ERROR: Input tree has errors, aborting (use -f to force output)\n"
    )


@pytest.mark.parametrize("preceding", [
    "",
    "/tmp/core-234567.s: Assembler messages:\n"
    "/tmp/core-234567.s:11: Error: unrelated instruction\n",
])
def test_kbuild_compiler_block_takes_precedence_over_earlier_output(preceding):
    diagnostic = "  CC      kernel/sched/core.o\nclang: error: unknown argument '-bad'\n"
    failure = "make[3]: *** [scripts/Makefile.build:273: kernel/sched/core.o] Error 1\n"
    error = find_kbuild_error(preceding + diagnostic + failure)['error']
    assert error._report == diagnostic
    assert error.error_type == "kbuild.compiler.error"
    assert error.error_summary == "clang: error: unknown argument '-bad'"


def test_kbuild_clang_assembler_report():
    # A silent build has no CC line tying the temporary .s file to the object.
    diagnostic = (
        "/tmp/core-231e74.s: Assembler messages:\n"
        "/tmp/core-231e74.s:1573: Error: unrecognized opcode `prefetch.r 0(a0)', "
        "extension `zicbop' required\n"
        "/tmp/core-231e74.s:1574: Error: unrecognized opcode `prefetch.r 64(a0)', "
        "extension `zicbop' required\n"
        "clang: error: assembler command failed with exit code 1 (use -v to see invocation)\n"
    )
    failure = (
        "make[3]: *** [/tmp/kci/linux/scripts/Makefile.build:273: "
        "kernel/sched/core.o] Error 1\n"
    )
    log = "make --silent --keep-going --jobs=8\n" + diagnostic + failure
    error = find_kbuild_error(log)['error']
    assert error.target == "kernel/sched/core.o"
    assert error.error_type == "kbuild.compiler.assembler_error"
    assert error.error_summary == (
        "unrecognized opcode `prefetch.r 0(a0)', extension `zicbop' required"
    )
    assert error._report == diagnostic

    # Only the excerpt should depend on the temporary file and timestamps.
    rerun = log.replace('/tmp/core-231e74', '/var/tmp/core-abc123')
    rerun = rerun.replace('1573', '1500')
    rerun = ''.join('00:01:02 ' + line for line in rerun.splitlines(keepends=True))
    other = find_kbuild_error(rerun)['error']
    assert other._signature == error._signature
    assert other._report.startswith("00:01:02 /var/tmp/core-abc123.s: Assembler messages:")


def test_kbuild_gcc_assembler_report():
    log_file = os.path.join(LOG_DIR, 'kbuild__xx_001.log')
    parsed_data = load_parser_and_parse_log(
        log_file, 'kbuild', tests.setup.PARSER_DEFS_FILE
    )
    error = parsed_data['errors'][0]
    assert error.target == "arch/arm64/kernel/vdso32/vgettimeofday.o"
    assert error.error_type == "kbuild.compiler.assembler_error"
    assert error.error_summary == "invalid barrier type -- `dmb ishld'"
    assert error._report.startswith("/tmp/cclji32d.s: Assembler messages:\n")
    assert error._report.count("invalid barrier type") == 6
    assert "make[" not in error._report


def test_kbuild_assembler_uses_the_block_before_make():
    # Parallel builds can compile core.o in several directories. A warning
    # from the failing source can also precede the actual assembler error.
    earlier = (
        "/tmp/core-234567.s: Assembler messages:\n"
        "/tmp/core-234567.s:11: Error: unrelated instruction\n"
        "kernel/sched/core.c:10:2: warning: unused variable\n"
    )
    diagnostic = (
        "/tmp/core-a12345.s: Assembler messages:\n"
        "/tmp/core-a12345.s:22: Warning: first warning\n"
        "/tmp/core-a12345.s:23: Error: invalid operand\n"
    )
    failure = "make[3]: *** [scripts/Makefile.build:273: kernel/sched/core.o] Error 1\n"
    error = find_kbuild_error(earlier + diagnostic + failure)['error']
    assert error.error_summary == "invalid operand"
    assert error._report == diagnostic


def test_kbuild_explicit_compiler_error_precedes_anonymous_assembly():
    diagnostic = "kernel/sched/core.c:21:4: error: undeclared identifier\n"
    unrelated = (
        "/tmp/ccabcdef.s: Assembler messages:\n"
        "/tmp/ccabcdef.s:11: Error: unrelated instruction\n"
    )
    failure = "make[3]: *** [scripts/Makefile.build:273: kernel/sched/core.o] Error 1\n"
    error = find_kbuild_error(diagnostic + unrelated + failure)['error']
    assert error.error_summary == "undeclared identifier"
    assert error.error_type == "kbuild.compiler.error"


@pytest.mark.parametrize("preceding", [
    "",
    "/tmp/core-abcdef.s: Assembler messages:\n"
    "/tmp/core-abcdef.s:10: Warning: no error here\n",
    "/tmp/core-db.s: Assembler messages:\n"
    "/tmp/core-db.s:220: Error: different source file\n",
    "/tmp/tiny-6ea42c.s: Assembler messages:\n"
    "/tmp/tiny-6ea42c.s:220: Error: invalid instruction\n"
    "clang: error: assembler command failed with exit code 1\n",
    "/tmp/ccabcdef.s: Assembler messages:\n"
    "/tmp/ccabcdef.s:220: Error: invalid instruction\n"
    "  CC      kernel/rcu/tiny.o\n",
])
def test_kbuild_compiler_make_fallback_report(preceding):
    # A different job's diagnostics must not be attributed to this object.
    failure = (
        "00:01:02 make[3]: *** [scripts/Makefile.build:273: kernel/sched/core.o] Error 1"
    )
    error = find_kbuild_error(preceding + failure)['error']
    assert error.error_type == "kbuild.compiler"
    assert error._report == failure + "\n"


def test_kbuild_generic_make_fallback_report():
    log_file = os.path.join(LOG_DIR, 'kbuild_025.log')
    parsed_data = load_parser_and_parse_log(
        log_file, 'kbuild', tests.setup.PARSER_DEFS_FILE
    )

    assert parsed_data['errors'][0]._report == (
        "00:13:13 make[5]: *** [/tmp/kci/linux/arch/x86/Makefile:269: "
        "arch/x86/include/generated/asm/cpufeaturemasks.h] Error 1\n"
    )


def test_kbuild_generic_preserves_diagnostic_line():
    log_file = os.path.join(LOG_DIR, 'kbuild_026.log')
    parsed_data = load_parser_and_parse_log(
        log_file, 'kbuild', tests.setup.PARSER_DEFS_FILE
    )

    assert parsed_data['errors'][0]._report == (
        "04:41:43 cp: cannot create regular file "
        "'/tmp/kci/artifacts/build/kselftest/arm64/signal/"
        "fake_sigreturn_bad_magic': File exists\n"
    )
