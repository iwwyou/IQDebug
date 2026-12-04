pragma solidity ^0.8.0;
contract Strict {
    struct E {
        address token;
        uint256 amt;
    }
    uint256[] heap;
    uint256 size;
    E[] batch;
    function f(uint256 v) external view returns (uint256 i) {
        while (i < size && heap[i] != v) {
            i++;
        }
    }
    function g(uint256 b) external view returns (uint256 c) {
        for (uint256 k = 0; k < 3; k++) {
            if (batch[b].token == address(0)) {
                c++;
            }
        }
    }
    function h(uint256 b, uint256 n) external returns (uint256 c) {
        uint256[] memory idx = new uint256[](n);
        for (uint256 k = 0; k < batch.length; k++) {
            if (batch[k].amt != 0) {
                uint256 e = idx[b]++;
                c += e;
            }
        }
    }
}
