#include "codepos.h"

void update_codepos(int type, int codeposition) {
  printf ("inserting new codepos value %ld %ld\n", type, codeposition);
//printf ("entered codepos\n");
  // declare where address of where new lineNo is stored
  CPtr arg_loc;
  // declare what should end up pointing to the unary term whose arg we set
  prolog_term term;
  // set a variable new_lineNo to be the tagged integer indicating a source line number
  //int new_lineNo;
  //Cell typec = makeint(type);
  Cell new_lineNo = makeint(codeposition);

    
  int tmp;
  // set term to point to where a new variable will be on the heap
  term = (prolog_term) hreg;
  // push that new variable onto the heap.
  new_heap_free(hreg);

  // call log_ith0 passing:
  //   2: the second element in the log_list
  //   The single basic global variable
  //   term: variable that will be unified with the answer returned
  //   1: indicating starting level of log_ith0  (just how it's written)
  // log_ith0(2, (prolog_term) (( (CPtr) glstack.low) +2), term, 1);  
  log_ith0(2+type, (prolog_term) (( (CPtr) glstack.low) +2), term, 1);
  // derefence the returned value to make term point either to a variable or
  //     to the sourceLineNo/1 record.
  XSB_Deref(term);

  // if first time and term is still a variable, then must build the new term
  if (isref(term)) {    
    // make variable term a tagged pointer to a record that will be on top of heap
    bind_cs((CPtr) term,hreg);  
    if (type == 0) {
      // push to heap a ptr to psc record for sourceLineNo/1 functor
      new_heap_functor(hreg, pair_psc(insert_psc("sourceLineNo0",1,(Psc)flags[CURRENT_MODULE],&tmp)));
    }
    else {
      new_heap_functor(hreg, pair_psc(insert_psc("sourceLineNo1",1,(Psc)flags[CURRENT_MODULE],&tmp)));
    }
    // push to heap a new variable as the one argument of this new unary term
    new_heap_free(hreg);
    // dereference term to ensure it points directly to the unary term we built
    XSB_Deref(term);
  }

  // set arg_loc to be address of argument of the sourceLineNo term
  //   (as returned by log_ith0 and dereferenced, except the first time)
  arg_loc = clref_val(term)+1;
  //printf ("uc4\n");
  // push to trail the value we are about to set, as pre-image
  push_pre_image_trail(arg_loc,new_lineNo);
  // set the argument to the new line number.
  bld_copy(arg_loc,new_lineNo);
  //printf ("inserted new codepos value %ld %ld\n", int_val(typec), int_val(new_lineNo));
  //printf ("inserted new codepos value %ld %ld\n", int_val(typec), int_val(new_lineNo));

}