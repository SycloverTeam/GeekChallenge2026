#pragma once

#include <type_traits>
#include <cstddef>

// MinGW.org GCC 6 ships the underlying C++ type traits but not their C++17
// variable-template spellings. Clang supports variable templates, so provide
// the missing standard-library surface while building the UPX host tool.
namespace std {
enum class align_val_t : size_t {};
template <class T> constexpr bool is_class_v = is_class<T>::value;
template <class T> constexpr bool is_const_v = is_const<T>::value;
template <class From, class To>
constexpr bool is_convertible_v = is_convertible<From, To>::value;
template <class T> constexpr bool is_integral_v = is_integral<T>::value;
template <class T>
constexpr bool is_nothrow_destructible_v = is_nothrow_destructible<T>::value;
template <class T> constexpr bool is_pointer_v = is_pointer<T>::value;
template <class T, class U> constexpr bool is_same_v = is_same<T, U>::value;
template <class T> constexpr bool is_signed_v = is_signed<T>::value;
template <class T>
constexpr bool is_standard_layout_v = is_standard_layout<T>::value;
template <class T>
constexpr bool is_trivially_copyable_v = is_trivially_copyable<T>::value;
template <class T> constexpr bool is_unsigned_v = is_unsigned<T>::value;
} // namespace std
