pragma solidity ^0.8.0;





library MinHeap {
    using MinHeap for MinHeapData;

    error HEAP_EMPTY();


    uint64 internal constant MAX_INT = 2**64 - 1;







    struct MinHeapData {
        uint64[] heap;
        uint32 heapSize;
    }







    function initialise(MinHeapData storage self, uint32 initialSize) internal {
        for (uint32 i = 0; i < initialSize; i++) {
            self.heap.push(MAX_INT);
        }
        self.heapSize = 0;
    }






    function add(MinHeapData storage self, uint64 value) internal {
        addToHeap(self, value);
    }






    function min(MinHeapData storage self) internal view returns (uint64 minimum) {
        if (size(self) == 0) {
            revert HEAP_EMPTY();
        }
        minimum = self.heap[0];
    }







    function remove(MinHeapData storage self, uint64 value) internal {
        removeExpiryFromHeap(self, value);
    }





    function pop(MinHeapData storage self) internal {
        popFromHeap(self);
    }






    function size(MinHeapData storage self) internal view returns (uint256 currentSize) {
        currentSize = self.heapSize;
    }






    function siftUp(MinHeapData storage self, uint256 index) internal {
        uint64 value = self.heap[index];
        while (index > 0) {
            uint256 parentIndex = (index - 1) / 2;
            if (self.heap[parentIndex] <= value) {
                break;
            }
            self.heap[index] = self.heap[parentIndex];
            index = parentIndex;
        }
        self.heap[index] = value;
    }






    function addToHeap(MinHeapData storage self, uint64 value) private {




        if (self.heapSize == self.heap.length) {
            self.heap.push(value);
        } else {
            self.heap[self.heapSize] = value;
        }
        uint256 index = self.heapSize++;
        siftUp(self, index);
    }





    function popFromHeap(MinHeapData storage self) private {

        if (self.heapSize == 0) {
            return;
        }

        uint64 last = self.heap[--self.heapSize];




        uint256 index = 0;
        while (index < self.heapSize) {

            uint256 leftChildIndex = (index * 2) + 1;
            uint256 rightChildIndex = leftChildIndex + 1;
            uint256 swapIndex = index;
            uint64 smallestValue = last;


            if (leftChildIndex < self.heapSize && self.heap[leftChildIndex] < smallestValue) {
                swapIndex = leftChildIndex;
                smallestValue = self.heap[leftChildIndex];
            }

            if (rightChildIndex < self.heapSize && self.heap[rightChildIndex] < smallestValue) {
                swapIndex = rightChildIndex;
            }

            if (swapIndex == index) {
                self.heap[index] = smallestValue;
                break;
            }

            self.heap[index] = self.heap[swapIndex];
            index = swapIndex;
        }
    }







    function removeExpiryFromHeap(MinHeapData storage self, uint64 value) private {
        uint256 index = 0;
        while (index < self.heapSize && self.heap[index] != value) {
            ++index;
        }
        if (index == self.heapSize) {
            return;
        }
        if (index != 0) {


            self.heap[index] = 0;
            siftUp(self, index);
        }

        popFromHeap(self);
    }
}