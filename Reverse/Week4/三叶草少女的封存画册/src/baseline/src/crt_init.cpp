#include "anti_debug.h"
#include "crt_init.h"

#include <cstddef>

KeyDelegate g_key_delegate{};

using init_fn_t = void (*)();

#pragma section(".CRT$XCU", read)
// The first entry is a plain debugger tripwire. The environment probe and
// callback registration follow; the remaining key lanes are dispatched later
// through encoded tables from the callback.
extern "C" __declspec(allocate(".CRT$XCU")) init_fn_t g_init_table[] = {
    thunk_crt_tripwire,
    thunk_environment,
    register_thunk,
};

extern "C" __declspec(selectany) const std::size_t g_init_table_count =
    sizeof(g_init_table) / sizeof(g_init_table[0]);
