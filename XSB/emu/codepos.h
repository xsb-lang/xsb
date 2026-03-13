#ifndef __CODEPOS_H__
#define __CODEPOS_H__

#include <stdio.h>
//#include "context.h"
#include "xsb_config.h"
#include "export.h"
#include "heap_xsb.h"
#include "deref.h"
#include "cell_xsb.h"
#include "binding.h"
#include "psc_xsb.h"
#include "tab_structs.h"
#include "cell_def_xsb.h"
#include "register.h"
#include "psc_xsb.h"
#include "builtin.h"
#include "flags_xsb.h"


extern int log_ith0(CTXTdeclc Integer k, prolog_term t, prolog_term e, Integer n);
extern PrRef clref_to_prref(ClRef clref);
void update_codepos(int type,int codeposition);

#endif