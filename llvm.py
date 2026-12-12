# Optional second backend. The Apple frontend still produces the input IR.
import sys
from pathlib import Path
import llvmlite.binding as llvm
llvm.initialize_all_targets()
llvm.initialize_all_asmprinters()
llvm.initialize_native_asmparser()
print("LLVM",llvm.llvm_version_info,flush=True)
ir=llvm.parse_assembly(Path(sys.argv[1]).read_text().replace('"probe-stack"="__chkstk_darwin"',''))
ir.verify()
tm=llvm.Target.from_triple(ir.triple).create_target_machine(opt=3)
Path(sys.argv[2]).write_text(tm.emit_assembly(ir))
