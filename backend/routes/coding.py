from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from db import coding_progress_col, users_col

coding_bp = Blueprint("coding", __name__, url_prefix="/api/coding")


def _build_dsa_sheet():
    # Format: (day_num, day_title, topic, title, slug, difficulty, mins, companies)
    raw_items = [
        # Day 1 : Array (Part 1) — 5
        (1, "Day 1 : Array (Part 1)", "Arrays", "Merge Sorted Array", "merge-sorted-array", "Easy", 30, ["Amdocs", "Goldman Sachs", "Meta", "Amazon"]),
        (1, "Day 1 : Array (Part 1)", "Arrays", "Single Number", "single-number", "Easy", 30, ["Qualcomm", "Uber", "Airbnb", "Amazon"]),
        (1, "Day 1 : Array (Part 1)", "Arrays", "Best Time to Buy and Sell Stock", "best-time-to-buy-and-sell-stock", "Easy", 30, ["Salesforce", "Walmart", "Amazon", "Meta"]),
        (1, "Day 1 : Array (Part 1)", "Arrays", "Pow(x, n)", "powx-n", "Medium", 30, ["Meta", "Amazon", "Google", "LinkedIn"]),
        (1, "Day 1 : Array (Part 1)", "Arrays", "Majority Element", "majority-element", "Easy", 30, ["Google", "Amazon", "Microsoft", "Adobe"]),

        # Day 2 : Array (Part 2) — 6
        (2, "Day 2 : Array (Part 2)", "Arrays", "Find Missing and Repeated Values", "find-missing-and-repeated-values", "Easy", 25, ["Amazon", "Samsung", "Goldman Sachs"]),
        (2, "Day 2 : Array (Part 2)", "Arrays", "Maximum Subarray (Kadane's Algorithm)", "maximum-subarray", "Medium", 30, ["Microsoft", "Amazon", "Google", "Apple"]),
        (2, "Day 2 : Array (Part 2)", "Arrays", "Container With Most Water", "container-with-most-water", "Medium", 35, ["Meta", "Amazon", "Google", "Adobe"]),
        (2, "Day 2 : Array (Part 2)", "Arrays", "Sort Colors (Dutch National Flag)", "sort-colors", "Medium", 25, ["Microsoft", "Adobe", "Amazon", "Salesforce"]),
        (2, "Day 2 : Array (Part 2)", "Arrays", "3Sum", "3sum", "Medium", 40, ["Meta", "Amazon", "Google", "Apple"]),
        (2, "Day 2 : Array (Part 2)", "Arrays", "4Sum", "4sum", "Medium", 45, ["Amazon", "Google", "Apple", "Microsoft"]),

        # Day 3 : Array (Part 3) — 5
        (3, "Day 3 : Array (Part 3)", "Arrays", "Search a 2D Matrix", "search-a-2d-matrix", "Medium", 30, ["Amazon", "Microsoft", "Meta", "Oracle"]),
        (3, "Day 3 : Array (Part 3)", "Arrays", "Next Permutation", "next-permutation", "Medium", 35, ["Google", "Meta", "Amazon", "Uber"]),
        (3, "Day 3 : Array (Part 3)", "Arrays", "Merge Intervals", "merge-intervals", "Medium", 30, ["Meta", "Google", "Amazon", "Bloomberg"]),
        (3, "Day 3 : Array (Part 3)", "Arrays", "Longest Substring Without Repeating Characters", "longest-substring-without-repeating-characters", "Medium", 35, ["Amazon", "Google", "Meta", "Microsoft"]),
        (3, "Day 3 : Array (Part 3)", "Arrays", "Set Matrix Zeroes", "set-matrix-zeroes", "Medium", 30, ["Amazon", "Microsoft", "Oracle", "Adobe"]),

        # Day 4 : Array (Part 4) — 5
        (4, "Day 4 : Array (Part 4)", "Arrays", "Word Search", "word-search", "Medium", 40, ["Amazon", "Microsoft", "Uber", "Bloomberg"]),
        (4, "Day 4 : Array (Part 4)", "Arrays", "Product of Array Except Self", "product-of-array-except-self", "Medium", 30, ["Amazon", "Meta", "Apple", "Asana"]),
        (4, "Day 4 : Array (Part 4)", "Arrays", "Subarray Sum Equals K", "subarray-sum-equals-k", "Medium", 35, ["Meta", "Google", "Amazon", "Expedia"]),
        (4, "Day 4 : Array (Part 4)", "Arrays", "Find the Duplicate Number", "find-the-duplicate-number", "Medium", 35, ["Amazon", "Microsoft", "Adobe", "Qualcomm"]),
        (4, "Day 4 : Array (Part 4)", "Arrays", "Reverse Pairs (Count Inversions)", "reverse-pairs", "Hard", 50, ["Google", "Amazon", "Adobe", "Microsoft"]),

        # Day 5 : Array (Part 5) — 4
        (5, "Day 5 : Array (Part 5)", "Arrays", "Trapping Rain Water", "trapping-rain-water", "Hard", 45, ["Google", "Amazon", "Goldman Sachs", "Meta"]),
        (5, "Day 5 : Array (Part 5)", "Arrays", "Sliding Window Maximum", "sliding-window-maximum", "Hard", 45, ["Amazon", "Google", "Microsoft", "Uber"]),
        (5, "Day 5 : Array (Part 5)", "Arrays", "Largest Rectangle in Histogram", "largest-rectangle-in-histogram", "Hard", 50, ["Amazon", "Google", "Meta", "Adobe"]),
        (5, "Day 5 : Array (Part 5)", "Arrays", "Median of Two Sorted Arrays", "median-of-two-sorted-arrays", "Hard", 55, ["Google", "Amazon", "Microsoft", "Apple"]),

        # Day 6 : Strings (Part 1) — 6
        (6, "Day 6 : Strings (Part 1)", "Strings", "Valid Palindrome", "valid-palindrome", "Easy", 20, ["Meta", "Microsoft", "Apple", "Spotify"]),
        (6, "Day 6 : Strings (Part 1)", "Strings", "Valid Anagram", "valid-anagram", "Easy", 20, ["Amazon", "Google", "Uber", "Bloomberg"]),
        (6, "Day 6 : Strings (Part 1)", "Strings", "Reverse Words in a String", "reverse-words-in-a-string", "Medium", 25, ["Microsoft", "Amazon", "Cisco", "Apple"]),
        (6, "Day 6 : Strings (Part 1)", "Strings", "Remove All Occurrences of a Substring", "remove-all-occurrences-of-a-substring", "Medium", 25, ["Amazon", "Adobe", "Microsoft"]),
        (6, "Day 6 : Strings (Part 1)", "Strings", "Permutation in String", "permutation-in-string", "Medium", 35, ["Microsoft", "Oracle", "Amazon", "Google"]),
        (6, "Day 6 : Strings (Part 1)", "Strings", "String Compression", "string-compression", "Medium", 30, ["Expedia", "Microsoft", "Amazon", "Goldman Sachs"]),

        # Day 7 : Strings (Part 2) — 6
        (7, "Day 7 : Strings (Part 2)", "Strings", "Group Anagrams", "group-anagrams", "Medium", 30, ["Amazon", "Meta", "Google", "Walmart"]),
        (7, "Day 7 : Strings (Part 2)", "Strings", "Longest Common Prefix", "longest-common-prefix", "Easy", 20, ["Google", "Adobe", "Apple", "Amazon"]),
        (7, "Day 7 : Strings (Part 2)", "Strings", "Longest Palindromic Substring", "longest-palindromic-substring", "Medium", 40, ["Amazon", "Microsoft", "Google", "Cisco"]),
        (7, "Day 7 : Strings (Part 2)", "Strings", "Find the Index of the First Occurrence in a String", "find-the-index-of-the-first-occurrence-in-a-string", "Easy", 25, ["Meta", "Amazon", "Google", "Microsoft"]),
        (7, "Day 7 : Strings (Part 2)", "Strings", "Minimum Window Substring", "minimum-window-substring", "Hard", 50, ["Meta", "Amazon", "Uber", "LinkedIn"]),
        (7, "Day 7 : Strings (Part 2)", "Strings", "Roman to Integer", "roman-to-integer", "Easy", 20, ["Amazon", "Apple", "Adobe", "Meta"]),

        # Day 8 : Binary Search — 7
        (8, "Day 8 : Binary Search", "Binary Search", "Binary Search", "binary-search", "Easy", 15, ["Google", "Amazon", "Microsoft", "Apple"]),
        (8, "Day 8 : Binary Search", "Binary Search", "Search in Rotated Sorted Array", "search-in-rotated-sorted-array", "Medium", 35, ["Meta", "Amazon", "Microsoft", "LinkedIn"]),
        (8, "Day 8 : Binary Search", "Binary Search", "Peak Index in a Mountain Array", "peak-index-in-a-mountain-array", "Medium", 25, ["Google", "Amazon", "Uber", "Bloomberg"]),
        (8, "Day 8 : Binary Search", "Binary Search", "Single Element in a Sorted Array", "single-element-in-a-sorted-array", "Medium", 30, ["Google", "Amazon", "Meta", "Microsoft"]),
        (8, "Day 8 : Binary Search", "Binary Search", "Split Array Largest Sum (Book Allocation)", "split-array-largest-sum", "Hard", 45, ["Google", "Amazon", "Meta", "ByteDance"]),
        (8, "Day 8 : Binary Search", "Binary Search", "Capacity To Ship Packages Within D Days", "capacity-to-ship-packages-within-d-days", "Medium", 35, ["Amazon", "Google", "Meta", "Uber"]),
        (8, "Day 8 : Binary Search", "Binary Search", "Koko Eating Bananas", "koko-eating-bananas", "Medium", 35, ["Google", "Amazon", "Airbnb", "DoorDash"]),

        # Day 9 : Recursion & Backtracking (Part 1) — 5
        (9, "Day 9 : Recursion & Backtracking (Part 1)", "Recursion & Backtracking", "Fibonacci Number", "fibonacci-number", "Easy", 15, ["Amazon", "Adobe", "Apple", "Microsoft"]),
        (9, "Day 9 : Recursion & Backtracking (Part 1)", "Recursion & Backtracking", "Subsets", "subsets", "Medium", 30, ["Meta", "Amazon", "Google", "Bloomberg"]),
        (9, "Day 9 : Recursion & Backtracking (Part 1)", "Recursion & Backtracking", "Subsets II", "subsets-ii", "Medium", 35, ["Amazon", "Microsoft", "Bloomberg", "Adobe"]),
        (9, "Day 9 : Recursion & Backtracking (Part 1)", "Recursion & Backtracking", "Permutations", "permutations", "Medium", 35, ["Microsoft", "Amazon", "Google", "LinkedIn"]),
        (9, "Day 9 : Recursion & Backtracking (Part 1)", "Recursion & Backtracking", "Combination Sum", "combination-sum", "Medium", 35, ["Airbnb", "Amazon", "Meta", "Salesforce"]),

        # Day 10 : Recursion & Backtracking (Part 2) — 5
        (10, "Day 10 : Recursion & Backtracking (Part 2)", "Recursion & Backtracking", "Combination Sum II", "combination-sum-ii", "Medium", 40, ["Amazon", "Uber", "Snapchat", "Microsoft"]),
        (10, "Day 10 : Recursion & Backtracking (Part 2)", "Recursion & Backtracking", "Palindrome Partitioning", "palindrome-partitioning", "Medium", 40, ["Google", "Amazon", "Meta", "Bloomberg"]),
        (10, "Day 10 : Recursion & Backtracking (Part 2)", "Recursion & Backtracking", "N-Queens", "n-queens", "Hard", 50, ["Amazon", "Google", "Microsoft", "Apple"]),
        (10, "Day 10 : Recursion & Backtracking (Part 2)", "Recursion & Backtracking", "Sudoku Solver", "sudoku-solver", "Hard", 55, ["Google", "Amazon", "Uber", "Oracle"]),
        (10, "Day 10 : Recursion & Backtracking (Part 2)", "Recursion & Backtracking", "Letter Combinations of a Phone Number", "letter-combinations-of-a-phone-number", "Medium", 30, ["Amazon", "Google", "Meta", "Uber"]),

        # Day 11 : Linked List (Part 1) — 6
        (11, "Day 11 : Linked List (Part 1)", "Linked List", "Reverse Linked List", "reverse-linked-list", "Easy", 20, ["Amazon", "Microsoft", "Apple", "Google"]),
        (11, "Day 11 : Linked List (Part 1)", "Linked List", "Middle of the Linked List", "middle-of-the-linked-list", "Easy", 15, ["Adobe", "Amazon", "Google", "Qualcomm"]),
        (11, "Day 11 : Linked List (Part 1)", "Linked List", "Merge Two Sorted Lists", "merge-two-sorted-lists", "Easy", 20, ["Amazon", "Microsoft", "Meta", "Adobe"]),
        (11, "Day 11 : Linked List (Part 1)", "Linked List", "Linked List Cycle", "linked-list-cycle", "Easy", 20, ["Amazon", "Microsoft", "Goldman Sachs", "Apple"]),
        (11, "Day 11 : Linked List (Part 1)", "Linked List", "Linked List Cycle II", "linked-list-cycle-ii", "Medium", 30, ["Amazon", "Microsoft", "Oracle", "Samsung"]),
        (11, "Day 11 : Linked List (Part 1)", "Linked List", "Remove Nth Node From End of List", "remove-nth-node-from-end-of-list", "Medium", 25, ["Meta", "Amazon", "Google", "Apple"]),

        # Day 12 : Linked List (Part 2) — 6
        (12, "Day 12 : Linked List (Part 2)", "Linked List", "Intersection of Two Linked Lists", "intersection-of-two-linked-lists", "Easy", 25, ["Amazon", "Microsoft", "Adobe", "Airbnb"]),
        (12, "Day 12 : Linked List (Part 2)", "Linked List", "Palindrome Linked List", "palindrome-linked-list", "Easy", 25, ["Meta", "Amazon", "Microsoft", "Bloomberg"]),
        (12, "Day 12 : Linked List (Part 2)", "Linked List", "Add Two Numbers", "add-two-numbers", "Medium", 35, ["Amazon", "Google", "Microsoft", "Meta"]),
        (12, "Day 12 : Linked List (Part 2)", "Linked List", "Copy List with Random Pointer", "copy-list-with-random-pointer", "Medium", 40, ["Meta", "Amazon", "Microsoft", "Bloomberg"]),
        (12, "Day 12 : Linked List (Part 2)", "Linked List", "Flatten a Multilevel Doubly Linked List", "flatten-a-multilevel-doubly-linked-list", "Medium", 40, ["Meta", "Bloomberg", "Amazon", "Uber"]),
        (12, "Day 12 : Linked List (Part 2)", "Linked List", "Reverse Nodes in k-Group", "reverse-nodes-in-k-group", "Hard", 50, ["Microsoft", "Amazon", "Google", "ByteDance"]),

        # Day 13 : Stacks & Queues (Part 1) — 6
        (13, "Day 13 : Stacks & Queues (Part 1)", "Stacks & Queues", "Valid Parentheses", "valid-parentheses", "Easy", 20, ["Amazon", "Meta", "Google", "Bloomberg"]),
        (13, "Day 13 : Stacks & Queues (Part 1)", "Stacks & Queues", "Implement Stack using Queues", "implement-stack-using-queues", "Easy", 20, ["Amazon", "Microsoft", "Bloomberg"]),
        (13, "Day 13 : Stacks & Queues (Part 1)", "Stacks & Queues", "Implement Queue using Stacks", "implement-queue-using-stacks", "Easy", 20, ["Microsoft", "Amazon", "Apple", "Goldman Sachs"]),
        (13, "Day 13 : Stacks & Queues (Part 1)", "Stacks & Queues", "Next Greater Element I", "next-greater-element-i", "Easy", 25, ["Amazon", "Bloomberg", "Google"]),
        (13, "Day 13 : Stacks & Queues (Part 1)", "Stacks & Queues", "Next Greater Element II", "next-greater-element-ii", "Medium", 30, ["Google", "Amazon", "Meta", "Flipkart"]),
        (13, "Day 13 : Stacks & Queues (Part 1)", "Stacks & Queues", "Min Stack", "min-stack", "Medium", 30, ["Amazon", "Bloomberg", "Microsoft", "Uber"]),

        # Day 14 : Stacks & Queues (Part 2) — 5
        (14, "Day 14 : Stacks & Queues (Part 2)", "Stacks & Queues", "Online Stock Span", "online-stock-span", "Medium", 30, ["Amazon", "Adobe", "Bloomberg", "Microsoft"]),
        (14, "Day 14 : Stacks & Queues (Part 2)", "Stacks & Queues", "Daily Temperatures", "daily-temperatures", "Medium", 30, ["Meta", "Google", "Amazon", "Apple"]),
        (14, "Day 14 : Stacks & Queues (Part 2)", "Stacks & Queues", "Asteroid Collision", "asteroid-collision", "Medium", 35, ["Amazon", "DoorDash", "Google", "Lyft"]),
        (14, "Day 14 : Stacks & Queues (Part 2)", "Stacks & Queues", "Simplify Path", "simplify-path", "Medium", 30, ["Meta", "Amazon", "Google", "Microsoft"]),
        (14, "Day 14 : Stacks & Queues (Part 2)", "Stacks & Queues", "Evaluate Reverse Polish Notation", "evaluate-reverse-polish-notation", "Medium", 25, ["LinkedIn", "Amazon", "Google", "Microsoft"]),

        # Day 15 : Stacks & Queues (Part 3) — 5
        (15, "Day 15 : Stacks & Queues (Part 3)", "Stacks & Queues", "LRU Cache", "lru-cache", "Medium", 45, ["Amazon", "Meta", "Google", "Microsoft"]),
        (15, "Day 15 : Stacks & Queues (Part 3)", "Stacks & Queues", "LFU Cache", "lfu-cache", "Hard", 55, ["Amazon", "Google", "Microsoft", "Salesforce"]),
        (15, "Day 15 : Stacks & Queues (Part 3)", "Stacks & Queues", "Gas Station", "gas-station", "Medium", 35, ["Amazon", "Google", "Microsoft", "Bloomberg"]),
        (15, "Day 15 : Stacks & Queues (Part 3)", "Stacks & Queues", "Rotting Oranges", "rotting-oranges", "Medium", 35, ["Amazon", "Microsoft", "Google", "Uber"]),
        (15, "Day 15 : Stacks & Queues (Part 3)", "Stacks & Queues", "Design Circular Queue", "design-circular-queue", "Medium", 30, ["Meta", "Apple", "Amazon", "Goldman Sachs"]),

        # Day 16 : Binary Trees (Part 1) — 6
        (16, "Day 16 : Binary Trees (Part 1)", "Binary Trees", "Binary Tree Preorder Traversal", "binary-tree-preorder-traversal", "Easy", 15, ["Google", "Amazon", "Microsoft"]),
        (16, "Day 16 : Binary Trees (Part 1)", "Binary Trees", "Binary Tree Inorder Traversal", "binary-tree-inorder-traversal", "Easy", 15, ["Microsoft", "Amazon", "Adobe"]),
        (16, "Day 16 : Binary Trees (Part 1)", "Binary Trees", "Binary Tree Postorder Traversal", "binary-tree-postorder-traversal", "Easy", 15, ["Meta", "Amazon", "Google"]),
        (16, "Day 16 : Binary Trees (Part 1)", "Binary Trees", "Binary Tree Level Order Traversal", "binary-tree-level-order-traversal", "Medium", 25, ["Amazon", "Microsoft", "Meta", "LinkedIn"]),
        (16, "Day 16 : Binary Trees (Part 1)", "Binary Trees", "Maximum Depth of Binary Tree", "maximum-depth-of-binary-tree", "Easy", 15, ["LinkedIn", "Amazon", "Google", "Apple"]),
        (16, "Day 16 : Binary Trees (Part 1)", "Binary Trees", "Diameter of Binary Tree", "diameter-of-binary-tree", "Easy", 25, ["Meta", "Amazon", "Google", "Microsoft"]),

        # Day 17 : Binary Trees (Part 2) — 6
        (17, "Day 17 : Binary Trees (Part 2)", "Binary Trees", "Same Tree", "same-tree", "Easy", 15, ["Amazon", "Bloomberg", "Google"]),
        (17, "Day 17 : Binary Trees (Part 2)", "Binary Trees", "Subtree of Another Tree", "subtree-of-another-tree", "Easy", 25, ["Amazon", "Meta", "Microsoft", "eBay"]),
        (17, "Day 17 : Binary Trees (Part 2)", "Binary Trees", "Balanced Binary Tree", "balanced-binary-tree", "Easy", 20, ["Amazon", "Google", "Spotify"]),
        (17, "Day 17 : Binary Trees (Part 2)", "Binary Trees", "Symmetric Tree", "symmetric-tree", "Easy", 20, ["Amazon", "Microsoft", "LinkedIn", "Apple"]),
        (17, "Day 17 : Binary Trees (Part 2)", "Binary Trees", "Invert Binary Tree", "invert-binary-tree", "Easy", 15, ["Google", "Amazon", "Apple", "Uber"]),
        (17, "Day 17 : Binary Trees (Part 2)", "Binary Trees", "Binary Tree Right Side View", "binary-tree-right-side-view", "Medium", 25, ["Meta", "Amazon", "Bloomberg", "ByteDance"]),

        # Day 18 : Binary Trees (Part 3) — 6
        (18, "Day 18 : Binary Trees (Part 3)", "Binary Trees", "Binary Tree Zigzag Level Order Traversal", "binary-tree-zigzag-level-order-traversal", "Medium", 30, ["Amazon", "Microsoft", "Meta", "Bloomberg"]),
        (18, "Day 18 : Binary Trees (Part 3)", "Binary Trees", "Lowest Common Ancestor of a Binary Tree", "lowest-common-ancestor-of-a-binary-tree", "Medium", 35, ["Meta", "Amazon", "Google", "LinkedIn"]),
        (18, "Day 18 : Binary Trees (Part 3)", "Binary Trees", "Binary Tree Paths", "binary-tree-paths", "Easy", 20, ["Meta", "Google", "Apple"]),
        (18, "Day 18 : Binary Trees (Part 3)", "Binary Trees", "Maximum Width of Binary Tree", "maximum-width-of-binary-tree", "Medium", 35, ["Amazon", "Google", "Microsoft", "Flipkart"]),
        (18, "Day 18 : Binary Trees (Part 3)", "Binary Trees", "All Nodes Distance K in Binary Tree", "all-nodes-distance-k-in-binary-tree", "Medium", 40, ["Meta", "Amazon", "Google", "Uber"]),
        (18, "Day 18 : Binary Trees (Part 3)", "Binary Trees", "Count Complete Tree Nodes", "count-complete-tree-nodes", "Easy", 25, ["Google", "Amazon", "Microsoft"]),

        # Day 19 : Binary Trees (Part 4) — 6
        (19, "Day 19 : Binary Trees (Part 4)", "Binary Trees", "Construct Binary Tree from Preorder and Inorder Traversal", "construct-binary-tree-from-preorder-and-inorder-traversal", "Medium", 35, ["Amazon", "Microsoft", "Bloomberg", "Adobe"]),
        (19, "Day 19 : Binary Trees (Part 4)", "Binary Trees", "Construct Binary Tree from Inorder and Postorder Traversal", "construct-binary-tree-from-inorder-and-postorder-traversal", "Medium", 35, ["Amazon", "Google", "Microsoft"]),
        (19, "Day 19 : Binary Trees (Part 4)", "Binary Trees", "Flatten Binary Tree to Linked List", "flatten-binary-tree-to-linked-list", "Medium", 30, ["Meta", "Microsoft", "Amazon", "Adobe"]),
        (19, "Day 19 : Binary Trees (Part 4)", "Binary Trees", "Populating Next Right Pointers in Each Node", "populating-next-right-pointers-in-each-node", "Medium", 30, ["Microsoft", "Amazon", "Meta", "Bloomberg"]),
        (19, "Day 19 : Binary Trees (Part 4)", "Binary Trees", "Binary Tree Maximum Path Sum", "binary-tree-maximum-path-sum", "Hard", 45, ["Meta", "Amazon", "Google", "DoorDash"]),
        (19, "Day 19 : Binary Trees (Part 4)", "Binary Trees", "Serialize and Deserialize Binary Tree", "serialize-and-deserialize-binary-tree", "Hard", 50, ["Meta", "Amazon", "LinkedIn", "Google"]),

        # Day 20 : BST (Part 1) — 5
        (20, "Day 20 : BST (Part 1)", "Binary Search Trees", "Search in a Binary Search Tree", "search-in-a-binary-search-tree", "Easy", 15, ["Amazon", "Microsoft", "Adobe"]),
        (20, "Day 20 : BST (Part 1)", "Binary Search Trees", "Insert into a Binary Search Tree", "insert-into-a-binary-search-tree", "Medium", 20, ["Goldman Sachs", "Amazon", "LinkedIn"]),
        (20, "Day 20 : BST (Part 1)", "Binary Search Trees", "Delete Node in a BST", "delete-node-in-a-bst", "Medium", 35, ["Amazon", "Microsoft", "Oracle", "Google"]),
        (20, "Day 20 : BST (Part 1)", "Binary Search Trees", "Validate Binary Search Tree", "validate-binary-search-tree", "Medium", 30, ["Amazon", "Meta", "Bloomberg", "Microsoft"]),
        (20, "Day 20 : BST (Part 1)", "Binary Search Trees", "Lowest Common Ancestor of a Binary Search Tree", "lowest-common-ancestor-of-a-binary-search-tree", "Medium", 25, ["Meta", "Amazon", "LinkedIn", "Apple"]),

        # Day 21 : BST (Part 2) — 5
        (21, "Day 21 : BST (Part 2)", "Binary Search Trees", "Kth Smallest Element in a BST", "kth-smallest-element-in-a-bst", "Medium", 25, ["Uber", "Amazon", "Google", "Meta"]),
        (21, "Day 21 : BST (Part 2)", "Binary Search Trees", "Convert Sorted Array to Binary Search Tree", "convert-sorted-array-to-binary-search-tree", "Easy", 20, ["Amazon", "Apple", "Airbnb"]),
        (21, "Day 21 : BST (Part 2)", "Binary Search Trees", "Construct Binary Search Tree from Preorder Traversal", "construct-binary-search-tree-from-preorder-traversal", "Medium", 30, ["Amazon", "Microsoft", "Meta"]),
        (21, "Day 21 : BST (Part 2)", "Binary Search Trees", "Binary Search Tree Iterator", "binary-search-tree-iterator", "Medium", 30, ["Meta", "Google", "Amazon", "Microsoft"]),
        (21, "Day 21 : BST (Part 2)", "Binary Search Trees", "Two Sum IV - Input is a BST", "two-sum-iv-input-is-a-bst", "Easy", 25, ["Amazon", "Google", "Meta"]),

        # Day 22 : BST (Part 3) — 5
        (22, "Day 22 : BST (Part 3)", "Binary Search Trees", "Recover Binary Search Tree", "recover-binary-search-tree", "Medium", 35, ["Microsoft", "Amazon", "Google"]),
        (22, "Day 22 : BST (Part 3)", "Binary Search Trees", "Balance a Binary Search Tree", "balance-a-binary-search-tree", "Medium", 30, ["Meta", "Amazon", "Google"]),
        (22, "Day 22 : BST (Part 3)", "Binary Search Trees", "Range Sum of BST", "range-sum-of-bst", "Easy", 20, ["Meta", "Google", "Amazon"]),
        (22, "Day 22 : BST (Part 3)", "Binary Search Trees", "Trim a Binary Search Tree", "trim-a-binary-search-tree", "Medium", 25, ["Bloomberg", "Adobe", "Amazon"]),
        (22, "Day 22 : BST (Part 3)", "Binary Search Trees", "Maximum Sum BST in Binary Tree", "maximum-sum-bst-in-binary-tree", "Hard", 50, ["Amazon", "Google", "Microsoft"]),

        # Day 23 : Heaps — 6
        (23, "Day 23 : Heaps", "Heaps & Priority Queue", "Kth Largest Element in an Array", "kth-largest-element-in-an-array", "Medium", 25, ["Meta", "Amazon", "Google", "LinkedIn"]),
        (23, "Day 23 : Heaps", "Heaps & Priority Queue", "Top K Frequent Elements", "top-k-frequent-elements", "Medium", 30, ["Amazon", "Meta", "Google", "Apple"]),
        (23, "Day 23 : Heaps", "Heaps & Priority Queue", "K Closest Points to Origin", "k-closest-points-to-origin", "Medium", 25, ["Meta", "Amazon", "Asana", "Uber"]),
        (23, "Day 23 : Heaps", "Heaps & Priority Queue", "Merge k Sorted Lists", "merge-k-sorted-lists", "Hard", 45, ["Amazon", "Meta", "Google", "Microsoft"]),
        (23, "Day 23 : Heaps", "Heaps & Priority Queue", "Find Median from Data Stream", "find-median-from-data-stream", "Hard", 45, ["Google", "Amazon", "Microsoft", "Apple"]),
        (23, "Day 23 : Heaps", "Heaps & Priority Queue", "Task Scheduler", "task-scheduler", "Medium", 35, ["Meta", "Amazon", "Uber", "Pinterest"]),

        # Day 24 : Tries — 5
        (24, "Day 24 : Tries", "Tries", "Implement Trie (Prefix Tree)", "implement-trie-prefix-tree", "Medium", 30, ["Google", "Amazon", "Microsoft", "Twitter"]),
        (24, "Day 24 : Tries", "Tries", "Design Add and Search Words Data Structure", "design-add-and-search-words-data-structure", "Medium", 35, ["Meta", "Amazon", "Google"]),
        (24, "Day 24 : Tries", "Tries", "Longest Common Prefix (Trie Approach)", "longest-common-prefix", "Easy", 20, ["Google", "Amazon", "Apple"]),
        (24, "Day 24 : Tries", "Tries", "Replace Words", "replace-words", "Medium", 30, ["Uber", "Google", "Amazon"]),
        (24, "Day 24 : Tries", "Tries", "Word Search II", "word-search-ii", "Hard", 55, ["Amazon", "Microsoft", "Uber", "Airbnb"]),

        # Day 25 : Graphs (Part 1) — 6
        (25, "Day 25 : Graphs (Part 1)", "Graphs", "Number of Islands", "number-of-islands", "Medium", 30, ["Amazon", "Meta", "Google", "Microsoft"]),
        (25, "Day 25 : Graphs (Part 1)", "Graphs", "Flood Fill", "flood-fill", "Easy", 20, ["Amazon", "Google", "Microsoft", "Palantir"]),
        (25, "Day 25 : Graphs (Part 1)", "Graphs", "Clone Graph", "clone-graph", "Medium", 35, ["Meta", "Amazon", "Google", "Bloomberg"]),
        (25, "Day 25 : Graphs (Part 1)", "Graphs", "Find if Path Exists in Graph", "find-if-path-exists-in-graph", "Easy", 20, ["Google", "Amazon", "Microsoft"]),
        (25, "Day 25 : Graphs (Part 1)", "Graphs", "Keys and Rooms", "keys-and-rooms", "Medium", 25, ["Amazon", "Google", "Apple"]),
        (25, "Day 25 : Graphs (Part 1)", "Graphs", "Max Area of Island", "max-area-of-island", "Medium", 30, ["Amazon", "DoorDash", "Google", "Meta"]),

        # Day 26 : Graphs (Part 2) — 6
        (26, "Day 26 : Graphs (Part 2)", "Graphs", "Course Schedule", "course-schedule", "Medium", 35, ["Amazon", "Meta", "Google", "Uber"]),
        (26, "Day 26 : Graphs (Part 2)", "Graphs", "Course Schedule II", "course-schedule-ii", "Medium", 35, ["Amazon", "Google", "Microsoft", "Meta"]),
        (26, "Day 26 : Graphs (Part 2)", "Graphs", "Is Graph Bipartite?", "is-graph-bipartite", "Medium", 35, ["Meta", "Amazon", "Google", "Microsoft"]),
        (26, "Day 26 : Graphs (Part 2)", "Graphs", "Find Eventual Safe States", "find-eventual-safe-states", "Medium", 35, ["Google", "Amazon", "Bloomberg"]),
        (26, "Day 26 : Graphs (Part 2)", "Graphs", "Surrounded Regions", "surrounded-regions", "Medium", 35, ["Google", "Amazon", "Uber"]),
        (26, "Day 26 : Graphs (Part 2)", "Graphs", "01 Matrix", "01-matrix", "Medium", 35, ["Google", "Amazon", "Meta"]),

        # Day 27 : Graphs (Part 3) — 7
        (27, "Day 27 : Graphs (Part 3)", "Graphs", "Network Delay Time (Dijkstra)", "network-delay-time", "Medium", 40, ["Google", "Amazon", "Microsoft"]),
        (27, "Day 27 : Graphs (Part 3)", "Graphs", "Cheapest Flights Within K Stops", "cheapest-flights-within-k-stops", "Medium", 40, ["Airbnb", "Amazon", "Google", "Uber"]),
        (27, "Day 27 : Graphs (Part 3)", "Graphs", "Path With Minimum Effort", "path-with-minimum-effort", "Medium", 40, ["Google", "Amazon", "Meta"]),
        (27, "Day 27 : Graphs (Part 3)", "Graphs", "Number of Provinces (DSU)", "number-of-provinces", "Medium", 30, ["Amazon", "Two Sigma", "Google"]),
        (27, "Day 27 : Graphs (Part 3)", "Graphs", "Redundant Connection", "redundant-connection", "Medium", 30, ["Google", "Amazon", "Apple"]),
        (27, "Day 27 : Graphs (Part 3)", "Graphs", "Accounts Merge", "accounts-merge", "Medium", 45, ["Meta", "Google", "Amazon"]),
        (27, "Day 27 : Graphs (Part 3)", "Graphs", "Word Ladder", "word-ladder", "Hard", 50, ["Amazon", "Meta", "Google", "LinkedIn"]),

        # Day 28 : Graphs (Part 4) — 7
        (28, "Day 28 : Graphs (Part 4)", "Graphs", "Min Cost to Connect All Points (MST)", "min-cost-to-connect-all-points", "Medium", 40, ["Amazon", "Google", "Microsoft"]),
        (28, "Day 28 : Graphs (Part 4)", "Graphs", "Find the City With the Smallest Number of Neighbors", "find-the-city-with-the-smallest-number-of-neighbors-at-a-threshold-distance", "Medium", 40, ["Amazon", "Google", "Uber"]),
        (28, "Day 28 : Graphs (Part 4)", "Graphs", "Critical Connections in a Network (Tarjan's)", "critical-connections-in-a-network", "Hard", 55, ["Amazon", "Google", "Microsoft"]),
        (28, "Day 28 : Graphs (Part 4)", "Graphs", "Swim in Rising Water", "swim-in-rising-water", "Hard", 45, ["Google", "Amazon", "Meta"]),
        (28, "Day 28 : Graphs (Part 4)", "Graphs", "Shortest Path in Binary Matrix", "shortest-path-in-binary-matrix", "Medium", 30, ["Meta", "Amazon", "Google"]),
        (28, "Day 28 : Graphs (Part 4)", "Graphs", "Pacific Atlantic Water Flow", "pacific-atlantic-water-flow", "Medium", 40, ["Google", "Amazon", "Meta"]),
        (28, "Day 28 : Graphs (Part 4)", "Graphs", "Longest Increasing Path in a Matrix", "longest-increasing-path-in-a-matrix", "Hard", 45, ["Google", "Meta", "Amazon"]),

        # Day 29 : DP (Part 1) — 5
        (29, "Day 29 : DP (Part 1)", "Dynamic Programming", "Climbing Stairs", "climbing-stairs", "Easy", 20, ["Amazon", "Google", "Adobe", "Apple"]),
        (29, "Day 29 : DP (Part 1)", "Dynamic Programming", "House Robber", "house-robber", "Medium", 30, ["Amazon", "Google", "Cisco", "Airbnb"]),
        (29, "Day 29 : DP (Part 1)", "Dynamic Programming", "House Robber II", "house-robber-ii", "Medium", 30, ["Google", "Amazon", "Microsoft"]),
        (29, "Day 29 : DP (Part 1)", "Dynamic Programming", "Coin Change", "coin-change", "Medium", 35, ["Amazon", "Google", "Microsoft", "Bloomberg"]),
        (29, "Day 29 : DP (Part 1)", "Dynamic Programming", "Longest Increasing Subsequence", "longest-increasing-subsequence", "Medium", 40, ["Google", "Amazon", "Microsoft", "Meta"]),

        # Day 30 : DP (Part 2) — 6
        (30, "Day 30 : DP (Part 2)", "Dynamic Programming", "Partition Equal Subset Sum", "partition-equal-subset-sum", "Medium", 35, ["Meta", "Amazon", "Google", "eBay"]),
        (30, "Day 30 : DP (Part 2)", "Dynamic Programming", "Target Sum", "target-sum", "Medium", 35, ["Meta", "Amazon", "Google"]),
        (30, "Day 30 : DP (Part 2)", "Dynamic Programming", "Coin Change II", "coin-change-ii", "Medium", 35, ["Amazon", "Bloomberg", "Google"]),
        (30, "Day 30 : DP (Part 2)", "Dynamic Programming", "Word Break", "word-break", "Medium", 35, ["Meta", "Amazon", "Google", "Apple"]),
        (30, "Day 30 : DP (Part 2)", "Dynamic Programming", "Decode Ways", "decode-ways", "Medium", 35, ["Meta", "Amazon", "Uber", "Google"]),
        (30, "Day 30 : DP (Part 2)", "Dynamic Programming", "Maximum Product Subarray", "maximum-product-subarray", "Medium", 30, ["LinkedIn", "Amazon", "Google", "Microsoft"]),

        # Day 31 : DP (Part 3) — 5
        (31, "Day 31 : DP (Part 3)", "Dynamic Programming", "Unique Paths", "unique-paths", "Medium", 25, ["Google", "Amazon", "Meta", "Bloomberg"]),
        (31, "Day 31 : DP (Part 3)", "Dynamic Programming", "Minimum Path Sum", "minimum-path-sum", "Medium", 30, ["Amazon", "Google", "Goldman Sachs"]),
        (31, "Day 31 : DP (Part 3)", "Dynamic Programming", "Longest Common Subsequence", "longest-common-subsequence", "Medium", 35, ["Amazon", "Google", "Microsoft", "DoorDash"]),
        (31, "Day 31 : DP (Part 3)", "Dynamic Programming", "Edit Distance", "edit-distance", "Medium", 45, ["Google", "Amazon", "Microsoft", "LinkedIn"]),
        (31, "Day 31 : DP (Part 3)", "Dynamic Programming", "Longest Palindromic Subsequence", "longest-palindromic-subsequence", "Medium", 35, ["Amazon", "LinkedIn", "Uber"]),

        # Day 32 : DP (Part 4) — 5
        (32, "Day 32 : DP (Part 4)", "Dynamic Programming", "Best Time to Buy and Sell Stock with Cooldown", "best-time-to-buy-and-sell-stock-with-cooldown", "Medium", 40, ["Google", "Amazon", "Adobe"]),
        (32, "Day 32 : DP (Part 4)", "Dynamic Programming", "Burst Balloons", "burst-balloons", "Hard", 55, ["Google", "Amazon", "Samsung"]),
        (32, "Day 32 : DP (Part 4)", "Dynamic Programming", "Regular Expression Matching", "regular-expression-matching", "Hard", 55, ["Meta", "Google", "Microsoft", "Coursera"]),
        (32, "Day 32 : DP (Part 4)", "Dynamic Programming", "Wildcard Matching", "wildcard-matching", "Hard", 50, ["Google", "Amazon", "Meta", "Bloomberg"]),
        (32, "Day 32 : DP (Part 4)", "Dynamic Programming", "Distinct Subsequences", "distinct-subsequences", "Hard", 45, ["Google", "Amazon", "Bloomberg"]),

        # Day 33 : Greedy — 6
        (33, "Day 33 : Greedy", "Greedy", "Assign Cookies", "assign-cookies", "Easy", 15, ["Amazon", "Google", "Adobe"]),
        (33, "Day 33 : Greedy", "Greedy", "Jump Game", "jump-game", "Medium", 25, ["Amazon", "Google", "Microsoft", "Apple"]),
        (33, "Day 33 : Greedy", "Greedy", "Jump Game II", "jump-game-ii", "Medium", 30, ["Amazon", "Google", "Apple", "DoorDash"]),
        (33, "Day 33 : Greedy", "Greedy", "Non-overlapping Intervals", "non-overlapping-intervals", "Medium", 30, ["Meta", "Amazon", "Google", "Salesforce"]),
        (33, "Day 33 : Greedy", "Greedy", "Minimum Number of Arrows to Burst Balloons", "minimum-number-of-arrows-to-burst-balloons", "Medium", 30, ["Microsoft", "Amazon", "Google"]),
        (33, "Day 33 : Greedy", "Greedy", "Partition Labels", "partition-labels", "Medium", 30, ["Amazon", "Google", "Meta"]),

        # Day 34 : Miscellaneous — 5
        (34, "Day 34 : Miscellaneous", "Miscellaneous", "Two Sum", "two-sum", "Easy", 20, ["Google", "Amazon", "Meta", "Apple"]),
        (34, "Day 34 : Miscellaneous", "Miscellaneous", "Spiral Matrix", "spiral-matrix", "Medium", 30, ["Microsoft", "Amazon", "Apple", "Oracle"]),
        (34, "Day 34 : Miscellaneous", "Miscellaneous", "Rotate Image", "rotate-image", "Medium", 30, ["Amazon", "Microsoft", "Apple", "Cisco"]),
        (34, "Day 34 : Miscellaneous", "Miscellaneous", "Number of 1 Bits", "number-of-1-bits", "Easy", 15, ["Apple", "Microsoft", "Qualcomm", "Nvidia"]),
        (34, "Day 34 : Miscellaneous", "Miscellaneous", "Counting Bits", "counting-bits", "Easy", 20, ["Amazon", "Google", "Apple"]),
    ]

    problems = []
    for idx, (day_num, day_title, topic, title, slug, diff, mins, companies) in enumerate(raw_items, start=1):
        pid = f"dsa_{idx:03d}"
        problems.append({
            "id": pid,
            "problem_id": pid,
            "number": idx,
            "day": day_num,
            "day_title": day_title,
            "topic": topic,
            "title": title,
            "slug": slug,
            "leetcode_url": f"https://leetcode.com/problems/{slug}/",
            "difficulty": diff,
            "estimated_mins": mins,
            "companies": companies,
        })
    return problems


DSA_PROBLEMS = _build_dsa_sheet()
DSA_SHEET = DSA_PROBLEMS
VALID_IDS = {p["problem_id"] for p in DSA_PROBLEMS}


def _user_id_candidates(identity: str):
    candidates = {identity}
    if ObjectId.is_valid(identity):
        u = users_col.find_one({"_id": ObjectId(identity)})
        if u:
            candidates.add(str(u["_id"]))
            if u.get("email"):
                candidates.add(u["email"])
    else:
        u = users_col.find_one({"email": identity})
        if u:
            candidates.add(str(u["_id"]))
    return list(candidates)


@coding_bp.route("/sheet", methods=["GET"])
@jwt_required()
def get_dsa_sheet():
    identity = get_jwt_identity()
    id_candidates = _user_id_candidates(identity)

    progress_docs = list(coding_progress_col.find({"user_id": {"$in": id_candidates}}))
    progress_map = {}
    for doc in progress_docs:
        pid = doc.get("problem_id")
        if not pid:
            continue
        existing = progress_map.get(pid, {})
        is_solved = doc.get("status") in ("Solved", "solved", "Completed", "completed") or existing.get("solved", False)
        is_bookmarked = bool(doc.get("bookmarked")) or existing.get("bookmarked", False)
        progress_map[pid] = {
            "solved": is_solved,
            "bookmarked": is_bookmarked,
            "notes": doc.get("notes") or existing.get("notes", ""),
        }

    enriched = []
    total_solved = 0
    diff_totals = {"Easy": 0, "Medium": 0, "Hard": 0}
    diff_solved = {"Easy": 0, "Medium": 0, "Hard": 0}

    for p in DSA_PROBLEMS:
        st = progress_map.get(p["problem_id"], {"solved": False, "bookmarked": False, "notes": ""})
        diff = p["difficulty"]
        diff_totals[diff] = diff_totals.get(diff, 0) + 1
        if st["solved"]:
            total_solved += 1
            diff_solved[diff] = diff_solved.get(diff, 0) + 1

        enriched.append({
            **p,
            "solved": st["solved"],
            "bookmarked": st["bookmarked"],
            "notes": st["notes"],
        })

    return jsonify({
        "sheet_title": "DSA Sheet — 190 Most Asked Interview Questions",
        "total_problems": len(DSA_PROBLEMS),
        "total_solved": total_solved,
        "difficulty_stats": {
            "Easy": {"solved": diff_solved["Easy"], "total": diff_totals["Easy"]},
            "Medium": {"solved": diff_solved["Medium"], "total": diff_totals["Medium"]},
            "Hard": {"solved": diff_solved["Hard"], "total": diff_totals["Hard"]},
        },
        "problems": enriched,
    }), 200


@coding_bp.route("/progress", methods=["POST"])
@jwt_required()
def update_problem_progress():
    identity = get_jwt_identity()
    data = request.get_json(silent=True) or {}
    problem_id = (data.get("problem_id") or "").strip()

    if problem_id not in VALID_IDS:
        return jsonify({"error": "Invalid problem ID."}), 400

    update_fields = {"updated_at": datetime.now(timezone.utc)}

    if "solved" in data:
        solved = bool(data["solved"])
        update_fields["status"] = "Solved" if solved else "Pending"
        update_fields["solved"] = solved

    if "bookmarked" in data:
        update_fields["bookmarked"] = bool(data["bookmarked"])

    if "notes" in data:
        update_fields["notes"] = str(data["notes"] or "")[:1000]

    coding_progress_col.update_one(
        {"user_id": identity, "problem_id": problem_id},
        {"$set": update_fields, "$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
        upsert=True,
    )

    return jsonify({"message": "Progress updated", "problem_id": problem_id, **update_fields}), 200