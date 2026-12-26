// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;

// (이어서 165–) 식 안의 쓰기 × 읽는 자리 행렬 — temp/rmw/gen_rmw.py 가 만든다. 고치지 말고 생성기를 고칠 것.
interface IExt {
    function get(uint256 x) external view returns (uint256);
}

contract RMW {
    uint256 public n;
    mapping(uint256 => uint256) public m;
    mapping(uint256 => uint256) public mv;
    mapping(uint256 => mapping(uint256 => uint256)) public mm;
    IExt public ext;
    struct S {
        uint256 v;
        mapping(uint256 => uint256) w;
    }
    mapping(uint256 => S) internal sm;
    struct H {
        uint256 n;
    }
    H public h;
    event E(uint256 x);

    function inc() internal returns (uint256) {
        n += 1;
        return 0;
    }

    function incx() external returns (uint256) {
        n += 1;
        return 0;
    }

    function vget() internal view returns (uint256) {
        return n - 4;
    }

    function bumpH(H storage x) internal returns (uint256) {
        x.n += 1;
        return 0;
    }

    function add1(uint256 x) internal pure returns (uint256) {
        return x + 1;
    }

    function nr2a() internal view returns (uint256 x, uint256 y) {
        x = n;
        y = h.n + 1;
    }

    function nr2f() internal view returns (uint256 x, uint256 y) {
        x = h.n + 1;
        y = n;
    }

    function nr3a() internal view returns (uint256 x, uint256 y, uint256 z) {
        x = n;
        y = h.n + 2;
        z = m[1];
    }

    function nr3f() internal view returns (uint256 x, uint256 y, uint256 z) {
        x = m[1];
        y = n - 3;
        z = h.n + 2;
    }

    function f_binl_pi() external returns (uint256 a, uint256 r) {
        a = n++ + 1;
        r = mv[a];
    }

    function f_binr_pi() external returns (uint256 a, uint256 r) {
        a = 1 + n++;
        r = mv[a];
    }

    function f_sibr_pi() external returns (uint256 a, uint256 r) {
        a = n++ + n;
        r = mv[a];
    }

    function f_sibl_pi() external returns (uint256 a, uint256 r) {
        a = n + n++;
        r = mv[a];
    }

    function f_tern_pi() external returns (uint256 a, uint256 r) {
        a = n > 0 ? n++ : 0;
        r = mv[a];
    }

    function f_neg_pi() external returns (uint256 a, uint256 r) {
        a = ~(~(n++));
        r = mv[a];
    }

    function f_cast_pi() external returns (uint256 a, uint256 r) {
        a = uint256(uint128(n++));
        r = mv[a];
    }

    function f_keyr_pi() external returns (uint256 a, uint256 r) {
        a = m[n++];
        r = n;
    }

    function f_keyw_pi() external returns (uint256 a, uint256 r) {
        m[n++] = 9;
        a = n;
        r = m[n];
    }

    function f_keccak_pi() external returns (uint256 a, uint256 r) {
        a = uint256(keccak256(abi.encode(n++))) % 1000;
        r = n;
    }

    function f_emit_pi() external returns (uint256 a, uint256 r) {
        emit E(n++);
        a = n;
        r = n;
    }

    function f_icall_pi() external returns (uint256 a, uint256 r) {
        a = add1(n++);
        r = mv[a];
    }

    function f_ecall_pi() external returns (uint256 a, uint256 r) {
        a = ext.get(n++);
        r = n;
    }

    function f_tuple_pi() external returns (uint256 a, uint256 r) {
        (a, r) = (n++, n);
    }

    function f_ifc_pi() external returns (uint256 a, uint256 r) {
        if (n++ > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_loop_pi() external returns (uint256 a, uint256 r) {
        while (n++ < 8) {
        a += 1;
        }
        r = n;
    }

    function f_req_pi() external returns (uint256 a, uint256 r) {
        require(n++ > 1);
        a = n;
        r = n;
    }

    function f_ret_pi() external returns (uint256 a, uint256 r) {
        return (n++ + 1, n);
    }

    function f_cmpd_pi() external returns (uint256 a, uint256 r) {
        m[7] += n++;
        a = m[7];
        r = n;
    }

    function f_andc_pi() external returns (uint256 a, uint256 r) {
        if (n > 0 && n++ > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_chain1_pi() external returns (uint256 a, uint256 r) {
        a = mm[n][n++];
        r = n;
    }

    function f_chain2_pi() external returns (uint256 a, uint256 r) {
        a = mm[n++][n];
        r = n;
    }

    function f_binl_ip() external returns (uint256 a, uint256 r) {
        a = ++n + 1;
        r = mv[a];
    }

    function f_binr_ip() external returns (uint256 a, uint256 r) {
        a = 1 + ++n;
        r = mv[a];
    }

    function f_sibr_ip() external returns (uint256 a, uint256 r) {
        a = ++n + n;
        r = mv[a];
    }

    function f_sibl_ip() external returns (uint256 a, uint256 r) {
        a = n + ++n;
        r = mv[a];
    }

    function f_tern_ip() external returns (uint256 a, uint256 r) {
        a = n > 0 ? ++n : 0;
        r = mv[a];
    }

    function f_neg_ip() external returns (uint256 a, uint256 r) {
        a = ~(~(++n));
        r = mv[a];
    }

    function f_cast_ip() external returns (uint256 a, uint256 r) {
        a = uint256(uint128(++n));
        r = mv[a];
    }

    function f_keyr_ip() external returns (uint256 a, uint256 r) {
        a = m[++n];
        r = n;
    }

    function f_keyw_ip() external returns (uint256 a, uint256 r) {
        m[++n] = 9;
        a = n;
        r = m[n];
    }

    function f_keccak_ip() external returns (uint256 a, uint256 r) {
        a = uint256(keccak256(abi.encode(++n))) % 1000;
        r = n;
    }

    function f_emit_ip() external returns (uint256 a, uint256 r) {
        emit E(++n);
        a = n;
        r = n;
    }

    function f_icall_ip() external returns (uint256 a, uint256 r) {
        a = add1(++n);
        r = mv[a];
    }

    function f_ecall_ip() external returns (uint256 a, uint256 r) {
        a = ext.get(++n);
        r = n;
    }

    function f_tuple_ip() external returns (uint256 a, uint256 r) {
        (a, r) = (++n, n);
    }

    function f_ifc_ip() external returns (uint256 a, uint256 r) {
        if (++n > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_loop_ip() external returns (uint256 a, uint256 r) {
        while (++n < 8) {
        a += 1;
        }
        r = n;
    }

    function f_req_ip() external returns (uint256 a, uint256 r) {
        require(++n > 1);
        a = n;
        r = n;
    }

    function f_ret_ip() external returns (uint256 a, uint256 r) {
        return (++n + 1, n);
    }

    function f_cmpd_ip() external returns (uint256 a, uint256 r) {
        m[7] += ++n;
        a = m[7];
        r = n;
    }

    function f_andc_ip() external returns (uint256 a, uint256 r) {
        if (n > 0 && ++n > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_chain1_ip() external returns (uint256 a, uint256 r) {
        a = mm[n][++n];
        r = n;
    }

    function f_chain2_ip() external returns (uint256 a, uint256 r) {
        a = mm[++n][n];
        r = n;
    }

    function f_binl_pd() external returns (uint256 a, uint256 r) {
        a = n-- + 1;
        r = mv[a];
    }

    function f_binr_pd() external returns (uint256 a, uint256 r) {
        a = 1 + n--;
        r = mv[a];
    }

    function f_sibr_pd() external returns (uint256 a, uint256 r) {
        a = n-- + n;
        r = mv[a];
    }

    function f_sibl_pd() external returns (uint256 a, uint256 r) {
        a = n + n--;
        r = mv[a];
    }

    function f_tern_pd() external returns (uint256 a, uint256 r) {
        a = n > 0 ? n-- : 0;
        r = mv[a];
    }

    function f_neg_pd() external returns (uint256 a, uint256 r) {
        a = ~(~(n--));
        r = mv[a];
    }

    function f_cast_pd() external returns (uint256 a, uint256 r) {
        a = uint256(uint128(n--));
        r = mv[a];
    }

    function f_keyr_pd() external returns (uint256 a, uint256 r) {
        a = m[n--];
        r = n;
    }

    function f_keyw_pd() external returns (uint256 a, uint256 r) {
        m[n--] = 9;
        a = n;
        r = m[n];
    }

    function f_keccak_pd() external returns (uint256 a, uint256 r) {
        a = uint256(keccak256(abi.encode(n--))) % 1000;
        r = n;
    }

    function f_emit_pd() external returns (uint256 a, uint256 r) {
        emit E(n--);
        a = n;
        r = n;
    }

    function f_icall_pd() external returns (uint256 a, uint256 r) {
        a = add1(n--);
        r = mv[a];
    }

    function f_ecall_pd() external returns (uint256 a, uint256 r) {
        a = ext.get(n--);
        r = n;
    }

    function f_tuple_pd() external returns (uint256 a, uint256 r) {
        (a, r) = (n--, n);
    }

    function f_ifc_pd() external returns (uint256 a, uint256 r) {
        if (n-- > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_loop_pd() external returns (uint256 a, uint256 r) {
        while (n-- > 2) {
        a += 1;
        }
        r = n;
    }

    function f_req_pd() external returns (uint256 a, uint256 r) {
        require(n-- > 1);
        a = n;
        r = n;
    }

    function f_ret_pd() external returns (uint256 a, uint256 r) {
        return (n-- + 1, n);
    }

    function f_cmpd_pd() external returns (uint256 a, uint256 r) {
        m[7] += n--;
        a = m[7];
        r = n;
    }

    function f_andc_pd() external returns (uint256 a, uint256 r) {
        if (n > 0 && n-- > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_chain1_pd() external returns (uint256 a, uint256 r) {
        a = mm[n][n--];
        r = n;
    }

    function f_chain2_pd() external returns (uint256 a, uint256 r) {
        a = mm[n--][n];
        r = n;
    }

    function f_binl_dp() external returns (uint256 a, uint256 r) {
        a = --n + 1;
        r = mv[a];
    }

    function f_binr_dp() external returns (uint256 a, uint256 r) {
        a = 1 + --n;
        r = mv[a];
    }

    function f_sibr_dp() external returns (uint256 a, uint256 r) {
        a = --n + n;
        r = mv[a];
    }

    function f_sibl_dp() external returns (uint256 a, uint256 r) {
        a = n + --n;
        r = mv[a];
    }

    function f_tern_dp() external returns (uint256 a, uint256 r) {
        a = n > 0 ? --n : 0;
        r = mv[a];
    }

    function f_neg_dp() external returns (uint256 a, uint256 r) {
        a = ~(~(--n));
        r = mv[a];
    }

    function f_cast_dp() external returns (uint256 a, uint256 r) {
        a = uint256(uint128(--n));
        r = mv[a];
    }

    function f_keyr_dp() external returns (uint256 a, uint256 r) {
        a = m[--n];
        r = n;
    }

    function f_keyw_dp() external returns (uint256 a, uint256 r) {
        m[--n] = 9;
        a = n;
        r = m[n];
    }

    function f_keccak_dp() external returns (uint256 a, uint256 r) {
        a = uint256(keccak256(abi.encode(--n))) % 1000;
        r = n;
    }

    function f_emit_dp() external returns (uint256 a, uint256 r) {
        emit E(--n);
        a = n;
        r = n;
    }

    function f_icall_dp() external returns (uint256 a, uint256 r) {
        a = add1(--n);
        r = mv[a];
    }

    function f_ecall_dp() external returns (uint256 a, uint256 r) {
        a = ext.get(--n);
        r = n;
    }

    function f_tuple_dp() external returns (uint256 a, uint256 r) {
        (a, r) = (--n, n);
    }

    function f_ifc_dp() external returns (uint256 a, uint256 r) {
        if (--n > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_loop_dp() external returns (uint256 a, uint256 r) {
        while (--n > 2) {
        a += 1;
        }
        r = n;
    }

    function f_req_dp() external returns (uint256 a, uint256 r) {
        require(--n > 1);
        a = n;
        r = n;
    }

    function f_ret_dp() external returns (uint256 a, uint256 r) {
        return (--n + 1, n);
    }

    function f_cmpd_dp() external returns (uint256 a, uint256 r) {
        m[7] += --n;
        a = m[7];
        r = n;
    }

    function f_andc_dp() external returns (uint256 a, uint256 r) {
        if (n > 0 && --n > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_chain1_dp() external returns (uint256 a, uint256 r) {
        a = mm[n][--n];
        r = n;
    }

    function f_chain2_dp() external returns (uint256 a, uint256 r) {
        a = mm[--n][n];
        r = n;
    }

    function f_binl_ae() external returns (uint256 a, uint256 r) {
        a = (n += 2) + 1;
        r = mv[a];
    }

    function f_binr_ae() external returns (uint256 a, uint256 r) {
        a = 1 + (n += 2);
        r = mv[a];
    }

    function f_sibr_ae() external returns (uint256 a, uint256 r) {
        a = (n += 2) + n;
        r = mv[a];
    }

    function f_sibl_ae() external returns (uint256 a, uint256 r) {
        a = n + (n += 2);
        r = mv[a];
    }

    function f_tern_ae() external returns (uint256 a, uint256 r) {
        a = n > 0 ? (n += 2) : 0;
        r = mv[a];
    }

    function f_neg_ae() external returns (uint256 a, uint256 r) {
        a = ~(~((n += 2)));
        r = mv[a];
    }

    function f_cast_ae() external returns (uint256 a, uint256 r) {
        a = uint256(uint128((n += 2)));
        r = mv[a];
    }

    function f_keyr_ae() external returns (uint256 a, uint256 r) {
        a = m[(n += 2)];
        r = n;
    }

    function f_keyw_ae() external returns (uint256 a, uint256 r) {
        m[(n += 2)] = 9;
        a = n;
        r = m[n];
    }

    function f_keccak_ae() external returns (uint256 a, uint256 r) {
        a = uint256(keccak256(abi.encode((n += 2)))) % 1000;
        r = n;
    }

    function f_emit_ae() external returns (uint256 a, uint256 r) {
        emit E((n += 2));
        a = n;
        r = n;
    }

    function f_icall_ae() external returns (uint256 a, uint256 r) {
        a = add1((n += 2));
        r = mv[a];
    }

    function f_ecall_ae() external returns (uint256 a, uint256 r) {
        a = ext.get((n += 2));
        r = n;
    }

    function f_tuple_ae() external returns (uint256 a, uint256 r) {
        (a, r) = ((n += 2), n);
    }

    function f_ifc_ae() external returns (uint256 a, uint256 r) {
        if ((n += 2) > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_loop_ae() external returns (uint256 a, uint256 r) {
        while ((n += 2) < 8) {
        a += 1;
        }
        r = n;
    }

    function f_req_ae() external returns (uint256 a, uint256 r) {
        require((n += 2) > 1);
        a = n;
        r = n;
    }

    function f_ret_ae() external returns (uint256 a, uint256 r) {
        return ((n += 2) + 1, n);
    }

    function f_cmpd_ae() external returns (uint256 a, uint256 r) {
        m[7] += (n += 2);
        a = m[7];
        r = n;
    }

    function f_andc_ae() external returns (uint256 a, uint256 r) {
        if (n > 0 && (n += 2) > 5) {
        a = 1;
        } else {
        a = 2;
        }
        r = n;
    }

    function f_chain1_ae() external returns (uint256 a, uint256 r) {
        a = mm[n][(n += 2)];
        r = n;
    }

    function f_chain2_ae() external returns (uint256 a, uint256 r) {
        a = mm[(n += 2)][n];
        r = n;
    }

    function f_cbinl_call() external returns (uint256 a, uint256 r) {
        a = n + inc();
        r = mv[a];
    }

    function f_cbinr_call() external returns (uint256 a, uint256 r) {
        a = inc() + n;
        r = mv[a];
    }

    function f_cchain1_call() external returns (uint256 a, uint256 r) {
        a = mm[n][inc()];
        r = n;
    }

    function f_cchain2_call() external returns (uint256 a, uint256 r) {
        a = mm[inc()][n];
        r = n;
    }

    function f_ckeybin_call() external returns (uint256 a, uint256 r) {
        a = mv[inc() + n];
        r = n;
    }

    function f_cmember_call() external returns (uint256 a, uint256 r) {
        a = sm[n].w[inc()];
        r = n;
    }

    function f_cview_call() external returns (uint256 a, uint256 r) {
        a = mv[vget() + n];
        r = n;
    }

    function f_cview2_call() external returns (uint256 a, uint256 r) {
        a = vget() + n;
        r = mv[a];
    }

    function f_cthis_call() external returns (uint256 a, uint256 r) {
        a = this.incx() + n;
        r = mv[a];
    }

    function f_cref_call() external returns (uint256 a, uint256 r) {
        a = bumpH(h) + h.n;
        r = mv[a] + 1000 * h.n;
    }

    function f_nr2a_nr() external returns (uint256 a, uint256 r) {
        (uint256 p, uint256 q) = nr2a();
        a = mm[p][q];
        r = mv[q];
    }

    function f_nr2f_nr() external returns (uint256 a, uint256 r) {
        (uint256 p, uint256 q) = nr2f();
        a = mm[p][q];
        r = mv[p];
    }

    function f_nr3a_nr() external returns (uint256 a, uint256 r) {
        (uint256 p, uint256 q, uint256 s) = nr3a();
        a = mm[q][s];
        r = mv[p] + 1000 * q;
    }

    function f_nr3f_nr() external returns (uint256 a, uint256 r) {
        (uint256 p, uint256 q, uint256 s) = nr3f();
        a = mm[q][s];
        r = mv[s] + p;
    }

    function f_tbm_tb() external returns (uint256 a, uint256 r) {
        a = (n > 5 ? m : mv)[inc()];
        r = n;
    }

    function f_tbs_tb() external returns (uint256 a, uint256 r) {
        a = (n > 5 ? sm[n] : sm[1]).w[n++];
        r = n;
    }

}
